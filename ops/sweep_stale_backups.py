import argparse
import csv
import datetime
import hashlib
import os
from pathlib import Path


EXCLUDE_DIRS = {".git", "node_modules", "__pycache__", "build", ".venv", "venv", "dist", "target", "MO2_Suite_Release"}
BACKUP_PATTERNS = (".bak", ".bak_", ".pre_restore_")


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def append_cleanup_log(log_path: Path, timestamp: str, target_path: Path, backup_path: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "stale_backup_sweep", 0, target_path.name, str(target_path), backup_path])


def find_candidate_files(roots: list[Path], max_age_days: int) -> list[Path]:
    candidates = []
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=max_age_days)
    for root in roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
            for fname in filenames:
                if any(fname.endswith(p) for p in BACKUP_PATTERNS):
                    fpath = Path(dirpath) / fname
                    try:
                        mtime = datetime.datetime.fromtimestamp(fpath.stat().st_mtime, tz=datetime.timezone.utc)
                        if mtime < cutoff:
                            candidates.append(fpath)
                    except Exception:
                        pass
    return candidates


def group_by_base_name(files: list[Path]) -> dict[str, list[Path]]:
    groups = {}
    for f in files:
        base = f.name
        for pat in BACKUP_PATTERNS:
            if base.endswith(pat):
                base = base[: -len(pat)]
                break
        else:
            continue
        groups.setdefault(base, []).append(f)
    return groups


def select_for_deletion(groups: dict[str, list[Path]]) -> list[Path]:
    to_delete = []
    for base, files in groups.items():
        files_sorted = sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)
        for f in files_sorted[1:]:
            to_delete.append(f)
    return to_delete


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    script_lib = get_path("script_library", ".")
    outputs_root = get_path("outputs_root", ".")
    tools_root = get_path("tools_root", ".")
    default_roots = [str(outputs_root), str(script_lib.parent)]

    parser = argparse.ArgumentParser(description="Sweep stale backup artifacts across workspace roots.")
    parser.add_argument("--roots", nargs="+", default=default_roots)
    parser.add_argument("--max-age-days", type=int, default=30)
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--out-json", default=str(script_lib / "stale_backup_sweep_manifest.json"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    root_paths = [Path(r) for r in args.roots]
    candidates = find_candidate_files(root_paths, args.max_age_days)
    print(f"Found {len(candidates)} candidate backup files older than {args.max_age_days} days")

    groups = group_by_base_name(candidates)
    to_delete = select_for_deletion(groups)
    print(f"After retaining newest per base name: {len(to_delete)} files eligible for deletion")

    total_bytes = 0
    deleted_files = []

    for f in to_delete:
        try:
            size = f.stat().st_size
            sha = compute_sha256(f)
            if not args.dry_run:
                f.unlink()
                print(f"Deleted: {f} ({size} bytes, SHA-256: {sha})")
            else:
                print(f"Would delete: {f} ({size} bytes, SHA-256: {sha})")
            total_bytes += size
            deleted_files.append({"path": str(f), "size_bytes": size, "sha256": sha})
            if not args.dry_run:
                append_cleanup_log(Path(args.cleanup_log), utc_now, f, "")
        except Exception as e:
            print(f"Error processing {f}: {e}")

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "roots": [str(r) for r in root_paths],
        "max_age_days": args.max_age_days,
        "dry_run": args.dry_run,
        "candidates_found": len(candidates),
        "files_deleted": len(deleted_files),
        "total_bytes_reclaimed": total_bytes,
        "deleted_files": deleted_files,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, Path(args.out_json), manifest_sha256)

    print(f"\nManifest written to {args.out_json}")
    print(f"Manifest SHA-256: {manifest_sha256}")
    print(f"Total bytes reclaimed: {total_bytes}")


if __name__ == "__main__":
    main()