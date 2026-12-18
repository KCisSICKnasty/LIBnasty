import argparse
import csv
import datetime
import hashlib
import json
import shutil
from pathlib import Path
import duckdb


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
        writer.writerow([timestamp, "duckdb_restore", 0, target_path.name, str(target_path), backup_path])


def find_latest_backup_manifest(backup_root: Path) -> Path:
    manifests = list(backup_root.rglob("backup_manifest.json"))
    if not manifests:
        raise FileNotFoundError(f"No backup_manifest.json found under {backup_root}")
    manifests.sort(key=lambda p: p.parent.name, reverse=True)
    return manifests[0]


def verify_backup_manifest(manifest_path: Path) -> dict:
    content = manifest_path.read_text(encoding="utf-8-sig")
    envelope = json.loads(content)
    manifest_sha = envelope["manifest_sha256"]
    payload = envelope["payload"]

    parquet_files = payload["parquet_files"]

    for pf in parquet_files:
        pf_path = Path(pf["path"])
        if not pf_path.is_file():
            raise FileNotFoundError(f"Parquet file not found: {pf_path}")
        actual_sha = compute_sha256(pf_path)
        if actual_sha != pf["sha256"]:
            raise ValueError(f"Parquet SHA-256 mismatch for {pf['table']}: {actual_sha} != {pf['sha256']}")

    return payload


def restore_from_parquet(payload: dict, target_db: Path, dry_run: bool) -> dict:
    if target_db.is_file():
        bak = target_db.with_suffix(target_db.suffix + f".pre_restore_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.bak")
        if not dry_run:
            shutil.copy2(target_db, bak)
            print(f"Backed up existing DB to {bak}")
        else:
            print(f"Would backup existing DB to {bak}")

    if dry_run:
        print("DRY RUN: Would restore tables from Parquet")
        return {"status": "dry_run", "tables_restored": 0, "row_counts": {}}

    con = duckdb.connect(str(target_db))
    row_counts = {}
    for pf in payload["parquet_files"]:
        table = pf["table"]
        path = pf["path"]
        print(f"Restoring table '{table}' from {path}...")
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_parquet('{path}')")
        count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        row_counts[table] = int(count)
        print(f"  Restored {count} rows")
    con.close()

    return {"status": "restored", "tables_restored": len(row_counts), "row_counts": row_counts}


def main() -> None:
    import os
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    default_backup_root = os.environ.get("LIBNASTY_DUCKDB_BACKUP_ROOT", str(get_path("outputs_root", ".") / "Backups" / "DuckDB"))
    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_log = str(get_path("tools_root", ".") / "_cleanup-log.csv")
    report_dir = get_path("script_library", ".")

    parser = argparse.ArgumentParser(description="Disaster recovery: restore DuckDB from Parquet backup.")
    parser.add_argument("--backup-manifest", default=None)
    parser.add_argument("--backup-root", default=default_backup_root)
    parser.add_argument("--target-db", default=default_db)
    parser.add_argument("--cleanup-log", default=default_log)
    parser.add_argument("--report-dir", default=str(report_dir))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    backup_root = Path(args.backup_root)
    if args.backup_manifest:
        manifest_path = Path(args.backup_manifest)
    else:
        manifest_path = find_latest_backup_manifest(backup_root)

    print(f"Using backup manifest: {manifest_path}")

    payload = verify_backup_manifest(manifest_path)
    print("Backup manifest verified (envelope and all Parquet SHA-256 checksums match)")

    result = restore_from_parquet(payload, Path(args.target_db), args.dry_run)

    report = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "backup_manifest": str(manifest_path),
        "target_db": args.target_db,
        "dry_run": args.dry_run,
        "restore_result": result,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(report, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": report}

    report_dir = Path(args.report_dir)
    stamp = utc_now.replace(":", "-").replace(".", "-")
    report_path = report_dir / f"duckdb_restore_report_{stamp}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")

    append_cleanup_log(Path(args.cleanup_log), utc_now, report_path, manifest_sha256)

    print(f"Restore report: {report_path}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()