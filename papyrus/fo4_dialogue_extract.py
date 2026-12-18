import argparse
import datetime
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def load_string_tables(plugin_path: Path, language: str = "English") -> dict[int, str]:
    strings: dict[int, str] = {}
    strings_dir = plugin_path.parent / "Strings"
    stem = plugin_path.stem
    for ext in ("STRINGS", "DLSTRINGS", "ILSTRINGS"):
        table_path = strings_dir / f"{stem}_{language}.{ext}"
        if not table_path.is_file():
            continue
        raw = table_path.read_bytes()
        if len(raw) < 8:
            continue
        count, data_size = struct.unpack("<II", raw[:8])
        data_start = 8 + (count * 8)
        if len(raw) < data_start + data_size:
            continue
        for idx in range(count):
            entry_offset = 8 + (idx * 8)
            str_id, rel_offset = struct.unpack("<II", raw[entry_offset : entry_offset + 8])
            abs_offset = data_start + rel_offset
            if ext in ("DLSTRINGS", "ILSTRINGS"):
                if abs_offset + 4 > len(raw):
                    continue
                str_len = struct.unpack("<I", raw[abs_offset : abs_offset + 4])[0]
                text_bytes = raw[abs_offset + 4 : abs_offset + 4 + str_len]
                text = text_bytes.rstrip(b"\x00").decode("utf-8", errors="replace")
            else:
                end_idx = raw.find(b"\x00", abs_offset)
                if end_idx == -1:
                    end_idx = len(raw)
                text = raw[abs_offset:end_idx].decode("utf-8", errors="replace")
            if text:
                strings[str_id] = text
    return strings


def iter_subrecords(payload: bytes):
    pos = 0
    total = len(payload)
    pending_large_size = None
    while pos + 6 <= total:
        sub_type = payload[pos : pos + 4].decode("ascii", errors="replace")
        sub_size = struct.unpack("<H", payload[pos + 4 : pos + 6])[0]
        pos += 6
        if sub_type == "XXXX" and sub_size == 4 and pos + 4 <= total:
            pending_large_size = struct.unpack("<I", payload[pos : pos + 4])[0]
            pos += 4
            continue
        if pending_large_size is not None:
            sub_size = pending_large_size
            pending_large_size = None
        if pos + sub_size > total:
            break
        yield sub_type, payload[pos : pos + sub_size]
        pos += sub_size


def decode_zstring(data: bytes, localized: bool, string_table: dict[int, str]) -> str:
    if localized and len(data) == 4:
        str_id = struct.unpack("<I", data)[0]
        return string_table.get(str_id, "")
    return data.rstrip(b"\x00").decode("utf-8", errors="replace").strip()


def walk_records(buf: bytes, start: int, end: int, localized: bool, string_table: dict[int, str], state: dict) -> None:
    pos = start
    while pos + 24 <= end:
        rec_type = buf[pos : pos + 4].decode("ascii", errors="replace")
        data_size = struct.unpack("<I", buf[pos + 4 : pos + 8])[0]
        if rec_type == "GRUP":
            if data_size < 24 or pos + data_size > end:
                break
            group_label = buf[pos + 8 : pos + 12]
            group_type = struct.unpack("<I", buf[pos + 12 : pos + 16])[0]
            if group_type == 7:
                parent_dial_id = struct.unpack("<I", group_label)[0]
                state["active_dial_formid"] = parent_dial_id
            walk_records(buf, pos + 24, pos + data_size, localized, string_table, state)
            pos += data_size
            continue

        flags, form_id = struct.unpack("<II", buf[pos + 8 : pos + 16])
        rec_end = pos + 24 + data_size
        if rec_end > end:
            break

        raw_payload = buf[pos + 24 : rec_end]
        if (flags & 0x00040000) != 0 and len(raw_payload) >= 4:
            try:
                raw_payload = zlib.decompress(raw_payload[4:])
            except zlib.error:
                pos = rec_end
                continue

        if rec_type == "TES4":
            state["localized"] = (flags & 0x00000080) != 0
            state["esl"] = (flags & 0x00000200) != 0
            for sub_type, sub_data in iter_subrecords(raw_payload):
                if sub_type == "MAST":
                    state["masters"].append(sub_data.rstrip(b"\x00").decode("utf-8", errors="replace"))
        elif rec_type == "VTYP":
            edid = ""
            for sub_type, sub_data in iter_subrecords(raw_payload):
                if sub_type == "EDID":
                    edid = sub_data.rstrip(b"\x00").decode("utf-8", errors="replace")
                    break
            if edid:
                state["vtyps"][form_id] = edid
        elif rec_type == "NPC_":
            edid = ""
            vtyp_fid = 0
            tpl_fid = 0
            for sub_type, sub_data in iter_subrecords(raw_payload):
                if sub_type == "EDID":
                    edid = sub_data.rstrip(b"\x00").decode("utf-8", errors="replace")
                elif sub_type == "VTCK" and len(sub_data) >= 4:
                    vtyp_fid = struct.unpack("<I", sub_data[:4])[0]
                elif sub_type == "TPLT" and len(sub_data) >= 4:
                    tpl_fid = struct.unpack("<I", sub_data[:4])[0]
            state["npcs"][form_id] = {
                "form_id": form_id,
                "edid": edid,
                "vtyp_formid": vtyp_fid,
                "template_formid": tpl_fid,
            }
        elif rec_type == "QUST":
            edid = ""
            aliases: dict[int, dict] = {}
            current_alias_idx: int | None = None
            for sub_type, sub_data in iter_subrecords(raw_payload):
                if sub_type == "EDID" and current_alias_idx is None:
                    edid = sub_data.rstrip(b"\x00").decode("utf-8", errors="replace")
                elif sub_type == "ALST" and len(sub_data) >= 4:
                    current_alias_idx = struct.unpack("<I", sub_data[:4])[0]
                    aliases[current_alias_idx] = {"npc_formid": 0, "vtyp_formid": 0}
                elif sub_type == "ALLS" and len(sub_data) >= 4:
                    current_alias_idx = struct.unpack("<I", sub_data[:4])[0]
                    aliases[current_alias_idx] = {"npc_formid": 0, "vtyp_formid": 0}
                elif sub_type == "ALFR" and current_alias_idx is not None and len(sub_data) >= 4:
                    aliases[current_alias_idx]["npc_formid"] = struct.unpack("<I", sub_data[:4])[0]
                elif sub_type == "ALUA" and current_alias_idx is not None and len(sub_data) >= 4:
                    aliases[current_alias_idx]["npc_formid"] = struct.unpack("<I", sub_data[:4])[0]
                elif sub_type == "ALFV" and current_alias_idx is not None and len(sub_data) >= 4:
                    aliases[current_alias_idx]["vtyp_formid"] = struct.unpack("<I", sub_data[:4])[0]
                elif sub_type == "ALID" and current_alias_idx is not None:
                    aliases[current_alias_idx]["alias_name"] = sub_data.rstrip(b"\x00").decode("utf-8", errors="replace")
                elif sub_type == "ALED":
                    current_alias_idx = None
            state["qusts"][form_id] = {"form_id": form_id, "edid": edid, "aliases": aliases}
        elif rec_type == "DIAL":
            edid = ""
            full = ""
            quest_formid = 0
            for sub_type, sub_data in iter_subrecords(raw_payload):
                if sub_type == "EDID":
                    edid = sub_data.rstrip(b"\x00").decode("utf-8", errors="replace")
                elif sub_type == "FULL":
                    full = decode_zstring(sub_data, state["localized"], string_table)
                elif sub_type == "QSTI" and len(sub_data) >= 4:
                    quest_formid = struct.unpack("<I", sub_data[:4])[0]
            state["dials"][form_id] = {
                "form_id": form_id,
                "edid": edid,
                "full": full,
                "quest_formid": quest_formid,
            }
            state["active_dial_formid"] = form_id
        elif rec_type == "INFO":
            edid = ""
            responses: list[tuple[int, str]] = []
            current_resp_num = 1
            anm_npc_fid = 0
            alias_idx = -1
            ctda_speaker_fid = 0
            ctda_vtyp_fid = 0
            for sub_type, sub_data in iter_subrecords(raw_payload):
                if sub_type == "EDID":
                    edid = sub_data.rstrip(b"\x00").decode("utf-8", errors="replace")
                elif sub_type == "ANAM" and len(sub_data) >= 4:
                    anm_npc_fid = struct.unpack("<I", sub_data[:4])[0]
                elif sub_type == "ALFA" and len(sub_data) >= 4:
                    alias_idx = struct.unpack("<i", sub_data[:4])[0]
                elif sub_type == "TRDT" and len(sub_data) >= 16:
                    current_resp_num = int(sub_data[12]) if sub_data[12] > 0 else 1
                elif sub_type == "NAM1":
                    text = decode_zstring(sub_data, state["localized"], string_table)
                    if text:
                        responses.append((current_resp_num, text))
                        current_resp_num += 1
                elif sub_type == "CTDA" and len(sub_data) >= 20:
                    func_idx, param1, param2 = struct.unpack("<HII", sub_data[8:18])
                    if func_idx == 72 and param1 != 0 and ctda_speaker_fid == 0:
                        ctda_speaker_fid = param1
                    elif func_idx == 426 and param1 != 0 and ctda_vtyp_fid == 0:
                        ctda_vtyp_fid = param1
            if responses:
                state["infos"].append(
                    {
                        "info_formid": form_id,
                        "info_edid": edid,
                        "dial_formid": state["active_dial_formid"],
                        "anam_npc_formid": anm_npc_fid,
                        "alias_idx": alias_idx,
                        "ctda_speaker_formid": ctda_speaker_fid,
                        "ctda_vtyp_formid": ctda_vtyp_fid,
                        "responses": responses,
                    }
                )
        pos = rec_end


def resolve_npc_vtyp(npc_fid: int, state: dict, visited: set[int] | None = None) -> int:
    if npc_fid == 0:
        return 0
    if visited is None:
        visited = set()
    if npc_fid in visited:
        return 0
    visited.add(npc_fid)
    npc = state["npcs"].get(npc_fid)
    if not npc:
        return 0
    if npc["vtyp_formid"] != 0:
        return npc["vtyp_formid"]
    if npc["template_formid"] != 0:
        return resolve_npc_vtyp(npc["template_formid"], state, visited)
    return 0


def resolve_info_speaker_and_vtyp(
    info: dict,
    state: dict,
    external_vtyp_map: dict[str, str],
    default_vtyp: str,
    default_speaker: str,
) -> tuple[int, str, int, str]:
    dial_meta = state["dials"].get(info["dial_formid"], {})
    qust_fid = dial_meta.get("quest_formid", 0)
    qust_meta = state["qusts"].get(qust_fid, {})
    aliases = qust_meta.get("aliases", {})

    speaker_npc_fid = info["anam_npc_formid"]
    vtyp_fid = info["ctda_vtyp_formid"]

    if speaker_npc_fid == 0 and info["alias_idx"] >= 0:
        alias_data = aliases.get(info["alias_idx"], {})
        speaker_npc_fid = alias_data.get("npc_formid", 0)
        if vtyp_fid == 0:
            vtyp_fid = alias_data.get("vtyp_formid", 0)

    if speaker_npc_fid == 0 and info["ctda_speaker_formid"] != 0:
        speaker_npc_fid = info["ctda_speaker_formid"]

    if vtyp_fid == 0 and speaker_npc_fid != 0:
        vtyp_fid = resolve_npc_vtyp(speaker_npc_fid, state)

    npc_meta = state["npcs"].get(speaker_npc_fid, {})
    npc_edid = npc_meta.get("edid", "")
    if not npc_edid and speaker_npc_fid != 0:
        npc_edid = f"NPC_{speaker_npc_fid:08X}"

    vtyp_edid = state["vtyps"].get(vtyp_fid, "")
    if not vtyp_edid and vtyp_fid != 0:
        vtyp_edid = external_vtyp_map.get(f"{vtyp_fid:08X}".upper(), "") or f"VTYP_{vtyp_fid:08X}"
    if not vtyp_edid and speaker_npc_fid != 0:
        vtyp_edid = external_vtyp_map.get(f"{speaker_npc_fid:08X}".upper(), "")
    if not vtyp_edid:
        vtyp_edid = default_vtyp

    speaker_id = (npc_edid or vtyp_edid or default_speaker).lower()
    return speaker_npc_fid, npc_edid, vtyp_fid, vtyp_edid


def format_voice_filename(form_id: int, resp_index: int, is_esl: bool) -> str:
    local_id = form_id & 0x00FFFFFF
    if is_esl and (local_id & 0xFFF000) == 0:
        hex_part = f"{local_id & 0x000FFF:08X}"
    else:
        hex_part = f"{local_id:08X}"
    return f"{hex_part}_{resp_index}"


def extract_plugin_lines(
    plugin_path: Path,
    out_root_dir: Path,
    manifest_out_path: Path,
    default_vtyp: str,
    default_speaker: str,
    vtyp_map_path: Path | None,
    speaker_map_path: Path | None,
    language: str,
    quest_filter: str,
) -> dict:
    raw_bytes = plugin_path.read_bytes()
    string_table = load_string_tables(plugin_path, language=language)
    external_vtyp_map = {}
    if vtyp_map_path and vtyp_map_path.is_file():
        loaded_vmap = json.loads(vtyp_map_path.read_text(encoding="utf-8-sig"))
        external_vtyp_map = {k.upper(): v for k, v in loaded_vmap.items()}

    speaker_override_map = {}
    if speaker_map_path and speaker_map_path.is_file():
        loaded_smap = json.loads(speaker_map_path.read_text(encoding="utf-8-sig"))
        speaker_override_map = {k.lower(): v for k, v in loaded_smap.items()}

    state = {
        "localized": False,
        "esl": plugin_path.suffix.lower() == ".esl",
        "masters": [],
        "vtyps": {},
        "npcs": {},
        "qusts": {},
        "dials": {},
        "infos": [],
        "active_dial_formid": 0,
    }
    walk_records(raw_bytes, 0, len(raw_bytes), False, string_table, state)

    master_count = len(state["masters"])
    is_esl = state["esl"]
    quest_filter_lower = quest_filter.lower()
    grouped_lines: dict[str, list[dict]] = {}
    speaker_registry: dict[str, dict] = {}

    for info in state["infos"]:
        info_fid = info["info_formid"]
        mod_index = (info_fid >> 24) & 0xFF
        if mod_index < master_count:
            continue
        dial_meta = state["dials"].get(info["dial_formid"], {})
        dial_edid = dial_meta.get("edid", "")
        if quest_filter_lower and quest_filter_lower not in dial_edid.lower() and quest_filter_lower not in info["info_edid"].lower():
            continue

        npc_fid, npc_edid, vtyp_fid, vtyp_edid = resolve_info_speaker_and_vtyp(
            info=info,
            state=state,
            external_vtyp_map=external_vtyp_map,
            default_vtyp=default_vtyp,
            default_speaker=default_speaker,
        )
        raw_speaker_key = (npc_edid or vtyp_edid or default_speaker).lower()
        mapped_speaker_id = speaker_override_map.get(raw_speaker_key) or speaker_override_map.get(vtyp_edid.lower()) or raw_speaker_key

        grouped_lines.setdefault(vtyp_edid, [])
        if mapped_speaker_id not in speaker_registry:
            speaker_registry[mapped_speaker_id] = {
                "speaker_id": mapped_speaker_id,
                "npc_formid": f"{npc_fid:08X}" if npc_fid else "",
                "npc_edid": npc_edid,
                "vtyp_formid": f"{vtyp_fid:08X}" if vtyp_fid else "",
                "vtyp_edid": vtyp_edid,
                "line_count": 0,
            }

        for resp_num, text in info["responses"]:
            line_id = format_voice_filename(info_fid, resp_num, is_esl)
            grouped_lines[vtyp_edid].append(
                {
                    "id": line_id,
                    "speaker_id": mapped_speaker_id,
                    "voice_type": vtyp_edid,
                    "npc_formid": f"{npc_fid:08X}" if npc_fid else "",
                    "npc_edid": npc_edid,
                    "vtyp_formid": f"{vtyp_fid:08X}" if vtyp_fid else "",
                    "text": text,
                    "info_formid": f"{info_fid:08X}",
                    "dial_edid": dial_edid,
                    "info_edid": info["info_edid"],
                }
            )
            speaker_registry[mapped_speaker_id]["line_count"] += 1

    out_root_dir.mkdir(parents=True, exist_ok=True)
    voice_type_exports = []
    total_lines = 0

    for vtyp_edid, lines in sorted(grouped_lines.items()):
        vtyp_dir = out_root_dir / vtyp_edid
        vtyp_dir.mkdir(parents=True, exist_ok=True)
        lines_file = vtyp_dir / "dialogue_lines.json"
        lines_file.write_text(json.dumps(lines, indent=2, ensure_ascii=False), encoding="utf-8")
        total_lines += len(lines)
        voice_type_exports.append(
            {
                "voice_type": vtyp_edid,
                "folder_path": str(vtyp_dir),
                "lines_json_path": str(lines_file),
                "line_count": len(lines),
                "lines_json_sha256": compute_sha256(lines_file),
            }
        )

    speaker_map_file = out_root_dir / "speaker_mappings.json"
    speaker_map_file.write_text(json.dumps(list(speaker_registry.values()), indent=2), encoding="utf-8")

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    payload = {
        "schema_version": "1.1.0",
        "generated_utc": utc_now,
        "plugin_path": str(plugin_path),
        "plugin_sha256": compute_sha256(plugin_path),
        "esl_flagged": is_esl,
        "localized_strings": state["localized"],
        "masters": state["masters"],
        "parsed_vtyps": len(state["vtyps"]),
        "parsed_npcs": len(state["npcs"]),
        "parsed_qusts": len(state["qusts"]),
        "dial_count": len(state["dials"]),
        "voice_type_count": len(voice_type_exports),
        "extracted_line_count": total_lines,
        "speaker_mappings_path": str(speaker_map_file),
        "voice_types": voice_type_exports,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    manifest_out_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_out_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return envelope


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve NPC_/VTYP speakers from ESP/ESL and export per-VoiceType --lines-json folders.")
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--out-root", default=str(get_path("outputs_root", ".") / "Staging" / "MO2_AI_Voice" / "by_voicetype"))
    parser.add_argument("--manifest", default=str(get_path("outputs_root", ".") / "Staging" / "MO2_AI_Voice" / "dialogue_extract_manifest.json"))
    parser.add_argument("--default-vtyp", default="NPCMCustomVoice")
    parser.add_argument("--default-speaker", default="chet_ref")
    parser.add_argument("--vtyp-map", default="")
    parser.add_argument("--speaker-map", default="")
    parser.add_argument("--language", default="English")
    parser.add_argument("--quest-filter", default="")
    args = parser.parse_args()

    envelope = extract_plugin_lines(
        plugin_path=Path(args.plugin),
        out_root_dir=Path(args.out_root),
        manifest_out_path=Path(args.manifest),
        default_vtyp=args.default_vtyp,
        default_speaker=args.default_speaker,
        vtyp_map_path=Path(args.vtyp_map) if args.vtyp_map else None,
        speaker_map_path=Path(args.speaker_map) if args.speaker_map else None,
        language=args.language,
        quest_filter=args.quest_filter,
    )
    payload = envelope["payload"]
    print(f"Extracted {payload['extracted_line_count']} lines across {payload['voice_type_count']} VoiceTypes -> {args.out_root}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()