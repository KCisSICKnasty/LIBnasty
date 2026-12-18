import argparse
import csv
import datetime
import hashlib
import json
import shutil
from pathlib import Path


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def append_cleanup_log(log_path: Path, timestamp: str, action: str, name: str, target_path: str, package: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, action, 0, name, target_path, package])


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def backup_file(path: Path) -> Path:
    bak = path.with_suffix(path.suffix + ".bak")
    shutil.copy2(path, bak)
    return bak


def find_all_paths(obj, path_prefix=""):
    paths = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            new_prefix = f"{path_prefix}.{k}" if path_prefix else k
            if isinstance(v, str) and (v.startswith("D:\\") or v.startswith("F:\\") or v.startswith("E:\\")):
                paths.append((new_prefix, v))
            elif isinstance(v, (dict, list)):
                paths.extend(find_all_paths(v, new_prefix))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            new_prefix = f"{path_prefix}[{i}]"
            paths.extend(find_all_paths(v, new_prefix))
    return paths


def set_nested_value(obj, path: str, value: str):
    parts = []
    current = ""
    in_bracket = False
    for ch in path:
        if ch == "." and not in_bracket:
            if current:
                parts.append(current)
                current = ""
        elif ch == "[":
            if current:
                parts.append(current)
                current = ""
            in_bracket = True
        elif ch == "]":
            in_bracket = False
        else:
            current += ch
    if current:
        parts.append(current)

    target = obj
    for i, part in enumerate(parts[:-1]):
        if part.isdigit():
            target = target[int(part)]
        else:
            target = target[part]
    last = parts[-1]
    if last.isdigit():
        target[int(last)] = value
    else:
        target[last] = value


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    script_lib = get_path("script_library", ".")
    outputs_root = get_path("outputs_root", ".")
    tools_root = get_path("tools_root", ".")
    base_dir = script_lib.parent

    default_roots = [
        str(base_dir / "Sources"),
        str(tools_root),
        str(base_dir / "Agents"),
        str(base_dir / "Installers"),
        str(base_dir / "Resource Library"),
        str(script_lib),
    ]

    parser = argparse.ArgumentParser(description="Repair registry paths in tools.json and papyrus_imports.json")
    parser.add_argument("--tools-json", default=str(outputs_root / "tools.json"))
    parser.add_argument("--papyrus-imports", default=str(script_lib / "papyrus_imports.json"))
    parser.add_argument("--roots", nargs="+", default=default_roots)
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--manifest", default=str(script_lib / "registry_path_repair_manifest.json"))
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    tools_path = Path(args.tools_json)
    papyrus_path = Path(args.papyrus_imports)

    tools_data = load_json(tools_path) if tools_path.is_file() else {}
    papyrus_data = load_json(papyrus_path) if papyrus_path.is_file() else {}

    tools_bak = backup_file(tools_path) if tools_path.is_file() else None
    papyrus_bak = backup_file(papyrus_path) if papyrus_path.is_file() else None

    if tools_bak:
        append_cleanup_log(Path(args.cleanup_log), utc_now, "backup", tools_bak.name, str(tools_bak), "tools.json")
    if papyrus_bak:
        append_cleanup_log(Path(args.cleanup_log), utc_now, "backup", papyrus_bak.name, str(papyrus_bak), "papyrus_imports.json")

    all_paths = find_all_paths(tools_data) + find_all_paths(papyrus_data)
    needed_names = {Path(p).name.lower() for _, p in all_paths}

    existing_files = {}
    roots = [Path(r) for r in args.roots]
    for root in roots:
        if root.is_dir():
            try:
                for entry in root.iterdir():
                    if entry.is_file() and not any(p in entry.parts for p in {".git", ".venv", "__pycache__", "build", "dist", "target", "node_modules"}):
                        if entry.name.lower() in needed_names:
                            existing_files[entry.name.lower()] = entry
            except Exception:
                pass

    repairs = []

    for data, label in [(tools_data, "tools.json"), (papyrus_data, "papyrus_imports.json")]:
        paths = find_all_paths(data)
        for json_path, old_path in paths:
            old_p = Path(old_path)
            if not old_p.exists():
                found = None
                if old_p.name.lower() in existing_files:
                    found = existing_files[old_p.name.lower()]
                if found and found != old_p:
                    new_path = str(found)
                    set_nested_value(data, json_path, new_path)
                    repairs.append({
                        "file": label,
                        "json_path": json_path,
                        "old_path": old_path,
                        "new_path": new_path,
                    })
                    append_cleanup_log(Path(args.cleanup_log), utc_now, "repair_path", f"{label}.{json_path}", new_path, old_path)

    if tools_path.is_file():
        if "tools" in tools_data and isinstance(tools_data["tools"], dict):
            for key, entry in tools_data["tools"].items():
                if isinstance(entry, dict) and "path" in entry:
                    p = Path(entry["path"])
                    if p.is_file():
                        entry["sha256"] = compute_sha256(p)
        save_json(tools_path, tools_data)

    if papyrus_path.is_file():
        save_json(papyrus_path, papyrus_data)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "tools_json_backup": str(tools_bak) if tools_bak else None,
        "papyrus_imports_backup": str(papyrus_bak) if papyrus_bak else None,
        "repairs": repairs,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.manifest).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, "repair_manifest", Path(args.manifest).name, args.manifest, manifest_sha256)

    print(f"Registry path repair complete. Repairs: {len(repairs)}")
    print(f"Manifest: {args.manifest}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()