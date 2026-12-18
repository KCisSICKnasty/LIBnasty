import argparse
import csv
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path
import duckdb

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


EXCLUDE_DIRS = {".git", "node_modules", "__pycache__", "build", ".venv", "venv", "dist", "target"}


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def canonical_payload_sha256(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()


def append_cleanup_log(log_path: Path, timestamp: str, target_path: Path, backup_path: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "manifest_integrity_audit", 0, target_path.name, str(target_path), backup_path])


def find_manifest_files(roots: list[Path]) -> list[Path]:
    manifests = []
    for root in roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
            for fname in filenames:
                if fname.endswith(".json"):
                    fpath = Path(dirpath) / fname
                    manifests.append(fpath)
    return manifests


def verify_manifest(file_path: Path) -> dict:
    try:
        content = file_path.read_text(encoding="utf-8")
        data = json.loads(content)
    except Exception as e:
        return {
            "file": str(file_path),
            "status": "parse_error",
            "error": str(e),
            "manifest_sha256": None,
            "computed_sha256": None,
        }

    if not isinstance(data, dict) or "manifest_sha256" not in data or "payload" not in data:
        return {
            "file": str(file_path),
            "status": "not_a_manifest",
            "error": "Missing manifest_sha256 or payload keys",
            "manifest_sha256": None,
            "computed_sha256": None,
        }

    manifest_sha = data["manifest_sha256"]
    payload = data["payload"]
    computed_sha = canonical_payload_sha256(payload)

    if manifest_sha == computed_sha:
        status = "verified"
    else:
        status = "mismatch"

    return {
        "file": str(file_path),
        "status": status,
        "error": None,
        "manifest_sha256": manifest_sha,
        "computed_sha256": computed_sha,
    }


def init_manifest_audits(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS manifest_audits (
            file_path VARCHAR PRIMARY KEY,
            status VARCHAR,
            manifest_sha256 VARCHAR,
            computed_sha256 VARCHAR,
            error VARCHAR,
            audited_utc VARCHAR
        )
        """
    )


def upsert_audits(con: duckdb.DuckDBPyConnection, results: list[dict], utc_now: str) -> None:
    for r in results:
        if r["status"] == "not_a_manifest":
            continue
        con.execute(
            "INSERT OR REPLACE INTO manifest_audits VALUES (?, ?, ?, ?, ?, ?)",
            [
                r["file"],
                r["status"],
                r["manifest_sha256"],
                r["computed_sha256"],
                r["error"],
                utc_now,
            ],
        )


def main() -> None:
    tools_root = get_path("tools_root", r"D:\Claude")
    script_lib = get_path("script_library", r"F:\Claude\Script Library")
    parser = argparse.ArgumentParser(description="Verify all manifest files across workspace roots.")
    parser.add_argument("--roots", nargs="+", default=[str(tools_root), r"E:\Claude", str(script_lib.parent)])
    parser.add_argument("--db", default=str(get_path("duckdb_path", r"D:\Claude\suite-index.duckdb")))
    parser.add_argument("--out-json", default=str(script_lib / "workspace_manifest_integrity.json"))
    parser.add_argument("--cleanup-log", default=str(script_lib.parent / "Tools" / "_cleanup-log.csv"))
    parser.add_argument("--fail-on-tamper", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    root_paths = [Path(r) for r in args.roots]
    manifest_files = find_manifest_files(root_paths)

    print(f"Scanning {len(manifest_files)} JSON files across {len(root_paths)} roots...")

    results = []
    for mf in manifest_files:
        result = verify_manifest(mf)
        if result["status"] != "not_a_manifest":
            results.append(result)

    verified = sum(1 for r in results if r["status"] == "verified")
    mismatched = sum(1 for r in results if r["status"] == "mismatch")
    parse_errors = sum(1 for r in results if r["status"] == "parse_error")

    print(f"Manifests found: {len(results)}")
    print(f"  Verified: {verified}")
    print(f"  Mismatched: {mismatched}")
    print(f"  Parse errors: {parse_errors}")

    if mismatched > 0:
        print("\nMISMATCHED MANIFESTS:")
        for r in results:
            if r["status"] == "mismatch":
                print(f"  {r['file']}")
                print(f"    Expected: {r['manifest_sha256']}")
                print(f"    Computed: {r['computed_sha256']}")

    db_path = Path(args.db)
    if db_path.is_file():
        con = duckdb.connect(str(db_path))
        init_manifest_audits(con)
        upsert_audits(con, results, utc_now)
        con.close()

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "roots": [str(r) for r in root_paths],
        "total_scanned": len(manifest_files),
        "manifests_checked": len(results),
        "verified_count": verified,
        "mismatched_count": mismatched,
        "parse_error_count": parse_errors,
        "results": results,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, Path(args.out_json), manifest_sha256)

    print(f"\nReport written to {args.out_json}")
    print(f"Manifest SHA-256: {manifest_sha256}")

    if args.fail_on_tamper and mismatched > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()