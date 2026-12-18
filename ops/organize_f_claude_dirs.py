import argparse
import csv
import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path
import duckdb


EXCLUDE_DIRS = {".git", ".venv", "venv", "__pycache__", "build", "dist", "target", "node_modules", ".idea", ".vscode"}
INSTALLER_EXTS = {".exe", ".msi", ".7z", ".zip", ".rar", ".tar.gz", ".tar", ".gz", ".bz2", ".xz"}
SDK_NAMES = {"commonlibf4", "f4se", "addresslibrary", "spdlog", "fmt", "nlohmann_json", "simpleini", "minhook"}
TOOL_NAMES = {"archive2", "bsarch", "fo4edit", "xedit", "xlodgen", "nifskope", "cmake", "xmake", "papyruscompiler"}
ASSET_EXTS = {".nif", ".dds", ".bgsm", ".bgem", ".hkx", ".fuz", ".lip", ".wav", ".tri", ".swf", ".esp", ".esl", ".esm", ".ba2", ".pex", ".psc"}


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


def should_exclude(path: Path) -> bool:
    for part in path.parts:
        if part in EXCLUDE_DIRS:
            return True
    return False


def categorize_installer(file_path: Path) -> str:
    name = file_path.name.lower()
    if any(sdk in name for sdk in ["sdk", "f4se", "commonlib", "address", "spdlog", "fmt", "nlohmann", "simpleini", "minhook"]):
        return "SDKs"
    if any(tool in name for tool in ["cmake", "xmake", "ninja", "vcpkg", "llvm", "clang", "ghidra"]):
        return "BuildTools"
    if any(tool in name for tool in ["archive2", "bsarch", "fo4edit", "xedit", "xlodgen", "nifskope", "loot", "wrye", "bae", "creationkit", "facefx", "dyndolod", "oscape"]):
        return "ModdingTools"
    if name.endswith(".whl") or "python" in name or "pip" in name:
        return "PythonWheels"
    return "Archives"


def categorize_asset(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext in {".nif"}:
        return "Meshes"
    if ext in {".dds", ".bgsm", ".bgem", ".tri"}:
        return "Textures"
    if ext in {".hkx"}:
        return "Animations"
    if ext in {".fuz", ".lip", ".wav"}:
        return "Audio"
    if ext in {".swf"}:
        return "UI"
    if ext in {".esp", ".esl", ".esm"}:
        return "Plugins"
    if ext in {".ba2"}:
        return "Archives"
    if ext in {".pex", ".psc"}:
        return "Scripts"
    return "Other"


def move_file(src: Path, dst: Path, dry_run: bool) -> bool:
    if dry_run:
        return True
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return True
    except Exception as e:
        print(f"Failed to move {src} -> {dst}: {e}")
        return False


def update_github_forks_path(db_path: Path, old_path: str, new_path: str) -> int:
    try:
        con = duckdb.connect(str(db_path))
        result = con.execute("UPDATE github_forks SET local_path = ? WHERE local_path = ?", [new_path, old_path])
        con.close()
        return result.rowcount if hasattr(result, 'rowcount') else 0
    except Exception:
        return 0


def process_root(root: Path, utc_now: str, cleanup_log: Path, dry_run: bool, db_path: Path, sources_dir: Path, tools_dir: Path, installers_dir: Path, resource_dir: Path) -> tuple[list, int]:
    moved = []
    reclaimed = 0
    if not root.is_dir():
        return moved, reclaimed

    print(f"Processing {root}...")
    try:
        entries = list(root.iterdir())
    except Exception:
        return moved, reclaimed

    for entry in entries:
        if should_exclude(entry):
            continue
        if entry.is_dir():
            name_lower = entry.name.lower()
            if any(sdk in name_lower for sdk in SDK_NAMES):
                dst = sources_dir / entry.name
                if move_file(entry, dst, dry_run):
                    moved.append({"from": str(entry), "to": str(dst), "category": "Sources/SDK"})
                    update_github_forks_path(db_path, str(entry), str(dst))
                    append_cleanup_log(cleanup_log, utc_now, "move_sdk", entry.name, str(dst), "Sources")
            elif any(tool in name_lower for tool in TOOL_NAMES):
                dst = tools_dir / entry.name
                if move_file(entry, dst, dry_run):
                    moved.append({"from": str(entry), "to": str(dst), "category": "Tools"})
                    append_cleanup_log(cleanup_log, utc_now, "move_tool", entry.name, str(dst), "Tools")
        elif entry.is_file():
            ext = entry.suffix.lower()
            name_lower = entry.name.lower()
            if ext in INSTALLER_EXTS:
                category = categorize_installer(entry)
                dst = installers_dir / category / entry.name
                if move_file(entry, dst, dry_run):
                    moved.append({"from": str(entry), "to": str(dst), "category": "Installer/" + category})
                    append_cleanup_log(cleanup_log, utc_now, "move_installer", entry.name, str(dst), category)
            elif ext in ASSET_EXTS or name_lower.endswith(tuple(ASSET_EXTS)):
                asset_cat = categorize_asset(entry)
                dst = resource_dir / asset_cat / entry.name
                if move_file(entry, dst, dry_run):
                    moved.append({"from": str(entry), "to": str(dst), "category": "Resource Library/" + asset_cat})
                    append_cleanup_log(cleanup_log, utc_now, "move_asset", entry.name, str(dst), asset_cat)
    return moved, reclaimed


def main() -> None:
    import sys
    repo_root = str(Path(__file__).resolve().parent.parent)
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from config.libnasty_paths import get_path

    script_lib = get_path("script_library", ".")
    tools_root = get_path("tools_root", ".")
    duckdb_default = get_path("duckdb_path", "suite-index.duckdb")
    base_root = Path(os.environ.get("LIBNASTY_BASE_ROOT", str(script_lib.parent)))
    sources_dir = Path(os.environ.get("LIBNASTY_SOURCES_DIR", str(base_root / "Sources")))
    agents_dir = Path(os.environ.get("LIBNASTY_AGENTS_DIR", str(base_root / "Agents")))
    installers_dir = Path(os.environ.get("LIBNASTY_INSTALLERS_DIR", str(base_root / "Installers")))
    resource_dir = Path(os.environ.get("LIBNASTY_RESOURCE_DIR", str(base_root / "Resource Library")))

    parser = argparse.ArgumentParser(description="Organize workspace directories (top-level only).")
    parser.add_argument("--roots", nargs="+", default=[
        str(sources_dir), str(tools_root), str(agents_dir),
        str(installers_dir), str(resource_dir), str(script_lib)
    ])
    parser.add_argument("--db", default=str(duckdb_default))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--manifest", default=str(script_lib / "f_claude_organization_manifest.json"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    roots = [Path(r) for r in args.roots]
    cleanup_log = Path(args.cleanup_log)

    for r in roots:
        r.mkdir(parents=True, exist_ok=True)

    all_moved = []
    total_reclaimed = 0

    for root in roots:
        moved, reclaimed = process_root(root, utc_now, cleanup_log, args.dry_run, Path(args.db), sources_dir, tools_root, installers_dir, resource_dir)
        all_moved.extend(moved)
        total_reclaimed += reclaimed
        print(f"  {root}: {len(moved)} items moved")

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "dry_run": args.dry_run,
        "roots": [str(r) for r in roots],
        "reclaimed_bytes": total_reclaimed,
        "moved_files": all_moved,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.manifest).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(cleanup_log, utc_now, "organization_manifest", Path(args.manifest).name, args.manifest, manifest_sha256)

    print(f"Organization complete. Manifest: {args.manifest}")
    print(f"Manifest SHA-256: {manifest_sha256}")
    print(f"Files moved: {len(all_moved)}")
    print(f"Bytes reclaimed: {total_reclaimed}")


if __name__ == "__main__":
    import json
    main()