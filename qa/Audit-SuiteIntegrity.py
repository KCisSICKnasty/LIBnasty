import argparse
import io
import json
import re
import struct
import sys
import zipfile
import zlib
from collections import defaultdict
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

WS = get_path("tools_root", ".")
OUTPUTS = get_path("outputs_root", ".")
DATA = get_path("fo4_root", ".") / "Data"
MANIFESTS = WS / "_Tools" / "manifests"
VANILLA = ["fallout4.esm", "dlcrobot.esm", "dlcworkshop01.esm", "dlccoast.esm", "dlcworkshop02.esm", "dlcworkshop03.esm", "dlcnukaworld.esm"]
FRAMEWORKS = {"cohesion", "codex", "mergenasty"}
REF_TYPES = {b"NAVM", b"REFR", b"ACHR", b"PGRE", b"PMIS", b"PARW", b"PBEA", b"PFLA", b"PCON", b"PBAR", b"PHZD"}
MODEL_SUBS = {b"MODL", b"MOD2", b"MOD3", b"MOD4", b"MOD5"}
SKIP_ITM_TYPES = {b"NAVM", b"NAVI", b"CELL", b"WRLD", b"LAND"}


class Plugin:
    def __init__(self, name, data, origin):
        self.name = name.lower()
        self.origin = origin
        self.masters = []
        self.flags = 0
        self.hedr = None
        self.new = {}
        self.overrides = {}
        self.deleted_refs = []
        self.models = set()
        self.scripts = set()
        self.ref_bytes = defaultdict(int)
        self.error = None
        try:
            self.parse(data)
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"

    def parse(self, data):
        if data[:4] != b"TES4":
            raise ValueError("not a TES4 plugin")
        size, self.flags = struct.unpack_from("<II", data, 4)
        pos = 24
        end = 24 + size
        while pos < end:
            t, s = struct.unpack_from("<4sH", data, pos)
            body = data[pos + 6: pos + 6 + s]
            if t == b"HEDR":
                self.hedr = struct.unpack_from("<fiI", body)
            elif t == b"MAST":
                self.masters.append(body.rstrip(b"\0").decode("cp1252").lower())
            pos += 6 + s
        self.walk(data, end, len(data))

    def walk(self, data, pos, end):
        nm = len(self.masters)
        while pos < end:
            t = data[pos:pos + 4]
            if t == b"GRUP":
                gsize = struct.unpack_from("<I", data, pos + 4)[0]
                self.walk(data, pos + 24, pos + gsize)
                pos += gsize
                continue
            size, flags, fid = struct.unpack_from("<III", data, pos + 4)
            body = data[pos + 24: pos + 24 + size]
            pos += 24 + size
            if flags & 0x40000:
                try:
                    body = zlib.decompress(body[4:])
                except zlib.error:
                    body = b""
            idx = fid >> 24
            key = (fid & 0xFFFFFF)
            if idx >= nm:
                self.new[key] = t.decode("ascii", "replace")
            else:
                self.overrides[(self.masters[idx], key)] = (t.decode("ascii", "replace"), body, flags)
            if flags & 0x20 and t in REF_TYPES:
                self.deleted_refs.append(f"{fid:08X} {t.decode()}")
            self.subrecords(t, body)

    def subrecords(self, rtype, body):
        pos = 0
        big = None
        n = len(body)
        while pos + 6 <= n:
            st, ss = struct.unpack_from("<4sH", body, pos)
            pos += 6
            if st == b"XXXX":
                big = struct.unpack_from("<I", body, pos)[0]
                pos += ss
                continue
            if big is not None:
                ss, big = big, None
            val = body[pos:pos + ss]
            pos += ss
            if st in MODEL_SUBS and val[:1] not in (b"", b"\0") and val.rstrip(b"\0").lower().endswith(b".nif"):
                self.models.add(val.rstrip(b"\0").decode("cp1252", "replace").replace("/", "\\").lower())
            elif st == b"VMAD":
                self.scripts.update(vmad_scripts(val))
            for i in range(0, len(val) - 3, 4):
                hi = val[i + 3]
                if hi < len(self.masters) and (val[i] or val[i + 1] or val[i + 2]):
                    self.ref_bytes[hi] += 1


def wstr(b, p):
    n = struct.unpack_from("<H", b, p)[0]
    return b[p + 2:p + 2 + n].decode("cp1252", "replace"), p + 2 + n


def vmad_value(b, p, typ, ver):
    if typ == 1:
        return p + 8
    if typ == 2:
        return wstr(b, p)[1]
    if typ in (3, 4):
        return p + 4
    if typ == 5:
        return p + 1
    if typ == 6:
        return vmad_value(b, p + 1, b[p], ver)
    if typ == 7:
        cnt = struct.unpack_from("<I", b, p)[0]
        p += 4
        for _ in range(cnt):
            p = wstr(b, p)[1]
            t = b[p]
            p += 2 if ver >= 4 else 1
            p = vmad_value(b, p, t, ver)
        return p
    if typ in (11, 12, 13, 14, 15, 17):
        cnt = struct.unpack_from("<I", b, p)[0]
        p += 4
        for _ in range(cnt):
            p = vmad_value(b, p, {11: 1, 12: 2, 13: 3, 14: 4, 15: 5, 17: 7}[typ], ver)
        return p
    raise ValueError(f"vmad type {typ}")


def vmad_scripts(b):
    names = []
    try:
        ver, fmt, cnt = struct.unpack_from("<hhH", b, 0)
        p = 6
        for _ in range(cnt):
            name, p = wstr(b, p)
            names.append(name)
            if ver >= 4:
                p += 1
            pc = struct.unpack_from("<H", b, p)[0]
            p += 2
            for _ in range(pc):
                p = wstr(b, p)[1]
                t = b[p]
                p += 2 if ver >= 4 else 1
                p = vmad_value(b, p, t, ver)
    except Exception:
        pass
    return {n.lower() for n in names if n and re.fullmatch(r"[A-Za-z0-9_:]+", n)}


def ba2_names(f):
    head = f.read(24)
    if head[:4] != b"BTDX":
        return set()
    ver, kind, count, nto = struct.unpack_from("<I4sIQ", head, 4)
    f.seek(nto)
    raw = f.read()
    out = set()
    p = 0
    for _ in range(count):
        if p + 2 > len(raw):
            break
        n = struct.unpack_from("<H", raw, p)[0]
        out.add(raw[p + 2:p + 2 + n].decode("cp1252", "replace").replace("/", "\\").lower())
        p += 2 + n
    return out


def latest_zips():
    found = {}
    if not OUTPUTS.exists():
        return found
    for d in OUTPUTS.iterdir():
        if not d.is_dir():
            continue
        base = re.sub(r"\s+\d+\.\d+\.\d+$", "", d.name).strip().lower()
        for z in d.glob("*.zip"):
            if re.search(r"pre-|superseded|backup|\bold\b|before", z.name, re.I):
                continue
            found[(base, str(z).lower())] = z
    return dict(sorted(found.items(), key=lambda kv: -kv[1].stat().st_mtime))


def load_plugins(only=None):
    plugins = {}
    archives = defaultdict(set)
    loose = defaultdict(set)
    for (base, _), z in latest_zips().items():
        if only and only.lower().replace("the ", "") not in base.replace("the ", ""):
            continue
        try:
            zf = zipfile.ZipFile(z)
        except zipfile.BadZipFile:
            continue
        with zf:
            for info in zf.infolist():
                low = info.filename.replace("/", "\\").lower()
                fn = low.rsplit("\\", 1)[-1]
                if fn.endswith((".esp", ".esm", ".esl")) and info.file_size < 400_000_000:
                    if fn in plugins:
                        plugins[fn].origin += f" | +variant {info.filename}"
                        continue
                    plugins[fn] = Plugin(fn, zf.read(info), f"{z} :: {info.filename}")
                elif fn.endswith(".ba2"):
                    try:
                        with zf.open(info) as f:
                            archives[str(z)] |= ba2_names(io.BufferedReader(f) if not f.seekable() else f)
                    except Exception:
                        pass
                else:
                    for top in ("meshes\\", "scripts\\"):
                        i = low.find(top)
                        if i >= 0:
                            loose[str(z)].add(low[i:])
    for cfg in WS.glob("*/build.config.json"):
        c = json.loads(cfg.read_text(encoding="utf-8"))
        pp = c.get("PluginPath")
        if pp and Path(pp).exists() and Path(pp).name.lower() not in plugins:
            if only and only.lower() not in c["ModName"].lower():
                continue
            plugins[Path(pp).name.lower()] = Plugin(Path(pp).name, Path(pp).read_bytes(), pp)
    return plugins, archives, loose


def vanilla_assets():
    names = set()
    for b in DATA.glob("*.ba2"):
        low = b.name.lower()
        if low.startswith(("fallout4 - ", "dlc", "cc")) and "textures" not in low:
            try:
                with open(b, "rb") as f:
                    names |= ba2_names(f)
            except OSError:
                pass
    for p in (DATA / "Scripts").glob("*.pex"):
        names.add("scripts\\" + p.name.lower())
    return names


def scan_bodies(name, wanted):
    path = DATA / name
    if not path.exists():
        return None
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 4)[0]
    masters = []
    i = 24
    while i < 24 + size:
        st = data[i:i + 4]
        sl = struct.unpack_from("<H", data, i + 4)[0]
        if st == b"MAST":
            masters.append(data[i + 6:i + 6 + sl].rstrip(b"\0").decode("cp1252").lower())
        i += 6 + sl
    found = {}
    pos = 24 + size
    while pos < len(data):
        if data[pos:pos + 4] == b"GRUP":
            pos += 24
            continue
        rsize, flags, fid = struct.unpack_from("<III", data, pos + 4)
        idx = fid >> 24
        owner = masters[idx] if idx < len(masters) else name
        key = (owner, fid & 0xFFFFFF)
        if key in wanted:
            body = data[pos + 24: pos + 24 + rsize]
            if flags & 0x40000:
                try:
                    body = zlib.decompress(body[4:])
                except zlib.error:
                    body = None
            found[key] = body
        pos += 24 + rsize
    return found


def itm_check(plugins):
    cands = []
    for p in plugins.values():
        for (m, k), (t, body, flags) in p.overrides.items():
            if m in VANILLA and t.encode() not in SKIP_ITM_TYPES and m in p.masters:
                cands.append((p, m, k, t, body))
    wanted = defaultdict(set)
    for p, m, k, t, body in cands:
        for mm in p.masters[p.masters.index(m):]:
            if mm not in plugins:
                wanted[mm].add((m, k))
    scanned = {name: scan_bodies(name, keys) for name, keys in wanted.items()}
    itms = defaultdict(list)
    for p, m, k, t, body in cands:
        prev = None
        unknown = False
        for mm in p.masters[p.masters.index(m):]:
            if mm in plugins:
                hit = plugins[mm].overrides.get((m, k))
                if hit is not None:
                    prev = hit[1]
            elif scanned.get(mm) is None:
                unknown = True
            elif (m, k) in scanned[mm]:
                prev = scanned[mm][(m, k)]
        if not unknown and prev is not None and prev == body:
            itms[p.name].append(f"{m}:{k:06X} {t}")
    return itms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod")
    ap.add_argument("--no-itm", action="store_true")
    ap.add_argument("--report", default=str(WS / "SUITE_AUDIT_REPORT.md"))
    a = ap.parse_args()
    plugins, archives, loose = load_plugins(a.mod if a.mod else None)
    if a.mod and not plugins:
        print(f"no plugins found for {a.mod}")
        return 2
    allp, _, _ = load_plugins() if a.mod else (plugins, archives, loose)
    if a.mod:
        _, archives, loose = load_plugins(a.mod)
    kc_names = set(allp)
    data_names = {p.name.lower() for p in DATA.glob("*.es[mpl]")}
    vassets = vanilla_assets()
    own_assets = set()
    for s in archives.values():
        own_assets |= s
    for s in loose.values():
        own_assets |= s

    report = {"plugins": {}, "overrides_shared": [], "errors": {}}
    for p in plugins.values():
        if p.error:
            report["errors"][p.name] = p.error
            continue
        newk = sorted(p.new)
        esl = bool(p.flags & 0x200)
        eligible = len(newk) <= 4096 and all(0x800 <= k <= 0xFFF or (p.hedr and p.hedr[0] >= 1.0 and 0x001 <= k <= 0xFFF) for k in newk)
        missing_masters = [m for m in p.masters if m not in VANILLA and m not in data_names and m not in kc_names]
        override_idx = defaultdict(int)
        for (m, k) in p.overrides:
            override_idx[m] += 1
        orphan = [m for i, m in enumerate(p.masters) if override_idx[m] == 0 and p.ref_bytes.get(i, 0) == 0]
        miss_models = sorted(x for x in p.models if ("meshes\\" + x) not in own_assets and ("meshes\\" + x) not in vassets)
        miss_scripts = sorted(s for s in p.scripts if f"scripts\\{s.replace(':', chr(92))}.pex" not in own_assets and f"scripts\\{s.replace(':', chr(92))}.pex" not in vassets)
        report["plugins"][p.name] = {
            "origin": p.origin,
            "esl_flag": esl,
            "esm_flag": bool(p.flags & 1),
            "hedr": list(p.hedr) if p.hedr else None,
            "masters": p.masters,
            "new_records": len(newk),
            "max_new_id": f"{newk[-1]:06X}" if newk else None,
            "esl_eligible_without_compaction": eligible,
            "esl_candidate_unflagged": eligible and not esl and bool(newk),
            "overrides": len(p.overrides),
            "deleted_refs": p.deleted_refs[:50],
            "deleted_refs_count": len(p.deleted_refs),
            "deleted_navmesh": [x for x in p.deleted_refs if x.endswith("NAVM")],
            "masters_not_found_locally": missing_masters,
            "masters_possibly_unused": orphan,
            "models_not_found": miss_models[:100],
            "models_not_found_count": len(miss_models),
            "scripts_not_found": miss_scripts[:100],
            "scripts_not_found_count": len(miss_scripts),
        }
    owners = defaultdict(list)
    for p in allp.values():
        for (m, k), (t, _, _) in p.overrides.items():
            owners[(m, k, t)].append(p.name)
    focus = set(plugins)
    for (m, k, t), who in owners.items():
        kc = [w for w in who if not w.startswith("cohesion")]
        if len(set(kc)) >= 2 and (not a.mod or focus & set(who)):
            report["overrides_shared"].append({"record": f"{m}:{k:06X}", "type": t, "plugins": sorted(set(kc)), "cohesion_resolves": any(w.startswith("cohesion") for w in who)})
    if not a.no_itm:
        report["itm"] = itm_check(plugins)

    MANIFESTS.mkdir(parents=True, exist_ok=True)
    out_json = MANIFESTS / ("conflict-matrix.json" if not a.mod else f"conflicts-{re.sub(r'[^a-z0-9]+', '-', a.mod.lower())}.json")
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = ["# SICKnasty Suite integrity audit", "", f"Generated by `_Tools/scripts/Audit-SuiteIntegrity.py`{' --mod ' + a.mod if a.mod else ''}. Plugins are read from the newest ZIP in each `F:\\Claude\\Claude outputs` folder, then from each project's `build.config.json` PluginPath. Static only: nothing here is a game test.", ""]
    pl = report["plugins"]
    lines += [f"- Plugins scanned: {len(pl)} (parse errors: {len(report['errors'])})",
              f"- ESL-eligible but not flagged: {sum(1 for v in pl.values() if v['esl_candidate_unflagged'])}",
              f"- Plugins with possibly unused masters: {sum(1 for v in pl.values() if v['masters_possibly_unused'])}",
              f"- Records overridden by 2+ KC plugins: {len(report['overrides_shared'])} ({sum(1 for o in report['overrides_shared'] if o['cohesion_resolves'])} also touched by a Cohesion patch)",
              f"- ITM records: {sum(len(v) for v in report.get('itm', {}).values())}", ""]
    lines += ["## Per plugin", "", "| Plugin | ESL | new | max id | eligible | overrides | UDR | ITM | masters not local | unused masters? | missing models | missing scripts |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for n, v in sorted(pl.items()):
        lines.append(f"| {n} | {'Y' if v['esl_flag'] else '-'} | {v['new_records']} | {v['max_new_id'] or ''} | {'Y' if v['esl_eligible_without_compaction'] else 'N'} | {v['overrides']} | {v['deleted_refs_count']} | {len(report.get('itm', {}).get(n, []))} | {', '.join(v['masters_not_found_locally'])} | {', '.join(v['masters_possibly_unused'])} | {v['models_not_found_count']} | {v['scripts_not_found_count']} |")
    lines += ["", "## Shared overrides (2+ KC plugins, Cohesion excluded)", ""]
    for o in sorted(report["overrides_shared"], key=lambda o: (o["cohesion_resolves"], o["record"]))[:400]:
        lines.append(f"- {o['record']} {o['type']}: {', '.join(o['plugins'])}{' (Cohesion patch present)' if o['cohesion_resolves'] else ''}")
    if report["errors"]:
        lines += ["", "## Parse errors", ""] + [f"- {k}: {v}" for k, v in report["errors"].items()]
    lines += ["", "Notes: 'masters not local' means the master is a third-party requirement that is not in the game Data folder or the Suite outputs; it is not an error by itself. 'unused masters?' is a heuristic (no override and no 4-byte value carrying that master index). Missing models/scripts exclude assets in the same ZIP, vanilla/DLC/CC archives and loose F4SE scripts; third-party masters' assets show up as missing.", f"JSON: {out_json}"]
    rp = Path(a.report) if not a.mod else MANIFESTS / f"conflicts-{re.sub(r'[^a-z0-9]+', '-', a.mod.lower())}.md"
    rp.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[4:10]))
    print("report:", rp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
