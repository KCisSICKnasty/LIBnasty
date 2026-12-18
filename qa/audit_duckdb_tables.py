import argparse
import csv
import datetime
import hashlib
import json
from pathlib import Path
import duckdb


def append_cleanup_log(log_path: Path, timestamp: str, report_path: Path, manifest_sha: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "duckdb_inventory_audit", 0, report_path.name, str(report_path), manifest_sha])


def get_table_columns(con: duckdb.DuckDBPyConnection, table_name: str) -> list[str]:
    cols = con.execute(f"PRAGMA table_info('{table_name}')").fetchall()
    return [c[1] for c in cols]


def find_timestamp_columns(columns: list[str]) -> list[str]:
    return [c for c in columns if c.endswith("_utc") or "timestamp" in c.lower()]


def audit_duckdb(db_path: Path) -> dict:
    if not db_path.is_file():
        raise FileNotFoundError(f"DuckDB database not found: {db_path}")

    con = duckdb.connect(str(db_path), read_only=True)
    tables = con.execute("SELECT table_name FROM information_schema.tables ORDER BY table_name").fetchall()
    table_names = [t[0] for t in tables]

    inventory = []
    for table in table_names:
        try:
            row_count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception:
            row_count = -1

        columns = get_table_columns(con, table)
        ts_cols = find_timestamp_columns(columns)
        latest_ts = None
        if ts_cols:
            for ts_col in ts_cols:
                try:
                    val = con.execute(f"SELECT MAX({ts_col}) FROM {table}").fetchone()[0]
                    if val:
                        latest_ts = val
                        break
                except Exception:
                    pass

        inventory.append({
            "table_name": table,
            "row_count": int(row_count) if row_count >= 0 else None,
            "columns": columns,
            "timestamp_columns": ts_cols,
            "latest_timestamp": latest_ts,
        })

    con.close()
    return inventory


def print_inventory_table(inventory: list[dict]) -> None:
    print("\n=== DuckDB Table Inventory ===")
    print(f"{'Table':<35} {'Rows':>10} {'Columns':>6} {'TS Cols':>8} {'Latest Timestamp'}")
    print("-" * 100)
    for item in inventory:
        table = item["table_name"]
        rows = str(item["row_count"]) if item["row_count"] is not None else "ERROR"
        cols = len(item["columns"])
        ts_cols = len(item["timestamp_columns"])
        latest = item["latest_timestamp"] or "N/A"
        if isinstance(latest, str) and len(latest) > 30:
            latest = latest[:30] + "..."
        print(f"{table:<35} {rows:>10} {cols:>6} {ts_cols:>8} {latest}")
    print()


def main() -> None:
    import sys
    repo_root = str(Path(__file__).resolve().parent.parent)
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from config.libnasty_paths import get_path

    duckdb_default = get_path("duckdb_path", r"D:\Claude\suite-index.duckdb")
    script_lib = get_path("script_library", r"F:\Claude\Script Library")
    tools_root = get_path("tools_root", r"F:\Claude\Tools")

    parser = argparse.ArgumentParser(description="Audit DuckDB tables, row counts, and latest timestamps.")
    parser.add_argument("--db", default=str(duckdb_default))
    parser.add_argument("--out-json", default=str(script_lib / "duckdb_inventory_manifest.json"))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    inventory = audit_duckdb(Path(args.db))
    print_inventory_table(inventory)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "database_path": str(args.db),
        "table_count": len(inventory),
        "tables": inventory,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, Path(args.out_json), manifest_sha256)
    print(f"Inventory written to {args.out_json}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()