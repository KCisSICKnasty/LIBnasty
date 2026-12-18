import argparse
import csv
import datetime
import hashlib
import json
import subprocess
from pathlib import Path
import duckdb


def run_cmd(cmd: list[str], cwd: Path) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def append_cleanup_log(log_path: Path, timestamp: str, report_path: Path, manifest_sha: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "suite_health_audit", 0, report_path.name, str(report_path), manifest_sha])


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_log = str(get_path("tools_root", ".") / "_cleanup-log.csv")

    parser = argparse.ArgumentParser(description="Audit KCisSICKnasty Suite health from DuckDB telemetry.")
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--cleanup-log", default=default_log)
    parser.add_argument("--fail-on-issues", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    if not Path(args.db).is_file():
        raise FileNotFoundError(f"DuckDB database not found: {args.db}")

    con = duckdb.connect(str(args.db))
    tables = con.execute("SHOW TABLES").fetchall()
    table_names = {t[0] for t in tables}

    issues = []
    metrics = {}

    if "github_forks" in table_names:
        forks = con.execute("SELECT COUNT(*) FROM github_forks").fetchone()[0]
        metrics["total_forks"] = forks
        high_risk = con.execute("SELECT COUNT(*) FROM github_forks WHERE status = 'missing_local_dir'").fetchone()[0]
        if high_risk > 0:
            issues.append(f"{high_risk} forks missing local directories")
    else:
        issues.append("Table github_forks missing")

    if "toolchain_bindings" in table_names:
        bindings = con.execute("SELECT COUNT(*) FROM toolchain_bindings").fetchone()[0]
        metrics["toolchain_bindings"] = bindings
        stale = con.execute("SELECT COUNT(*) FROM toolchain_bindings WHERE verified = 0 OR (expected_sha256 IS NOT NULL AND actual_sha256 IS NOT NULL AND expected_sha256 != actual_sha256)").fetchone()[0]
        if stale > 0:
            issues.append(f"{stale} stale toolchain bindings")
    else:
        issues.append("Table toolchain_bindings missing")

    if "mergenasty_runs" in table_names:
        runs = con.execute("SELECT COUNT(*) FROM mergenasty_runs").fetchone()[0]
        metrics["mergenasty_runs"] = runs
    else:
        issues.append("Table mergenasty_runs missing")

    if "github_upstream_audits" in table_names:
        conflicts = con.execute("SELECT COUNT(*) FROM github_upstream_audits WHERE merge_conflict_risk = 1").fetchone()[0]
        if conflicts > 0:
            issues.append(f"{conflicts} repos with upstream merge conflict risk")
    else:
        issues.append("Table github_upstream_audits missing")

    con.close()

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "metrics": metrics,
        "issues_found": len(issues),
        "issues": issues,
        "healthy": len(issues) == 0,
    }

    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}

    report_path = Path(args.cleanup_log).parent / f"suite_health_audit_{utc_now.replace(':', '-')}.json"
    report_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, report_path, manifest_sha256)

    print(f"Suite health audit: {metrics} | Issues: {len(issues)} -> {report_path}")
    print(f"Manifest SHA-256: {manifest_sha256}")

    if args.fail_on_issues and issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()