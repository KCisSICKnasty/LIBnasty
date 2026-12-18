import argparse
import csv
import datetime
import hashlib
import json
import subprocess
import time
from pathlib import Path
import duckdb


import os

_MERGENASTY_LOGS = os.environ.get("LIBNASTY_MERGENASTY_LOGS", "<MERGEnasty>/logs")
_STAGING_DIR = os.environ.get("LIBNASTY_STAGING_DIR", "<Staging>/MO2_Suite_Release")

DEFAULT_BENCHMARKS = [
    {
        "benchmark_id": "xedit_fix_codex_vs_claude",
        "job_name": "FO4 xEdit Pascal scripting & debugging",
        "candidates": [
            {"agent": "Codex", "model": "gpt-6.3-astra", "cmd": ["codex", "exec", "--model", "gpt-6.3-astra"]},
            {"agent": "Claude Code", "model": "claude-fable-5.2", "cmd": ["claude", "--model", "claude-fable-5.2", "-p"]},
        ],
        "prompt": f"Inspect {_MERGENASTY_LOGS} for any xEdit check anomalies, validate ESL 0x800-0xFFF bounds on Radhorses.esp, and output a JSON summary.",
    },
    {
        "benchmark_id": "ba2_audit_opencode_vs_claude",
        "job_name": "FO4 load order / conflict audit (LOOT, xEdit)",
        "candidates": [
            {"agent": "OpenCode", "model": "deepseek-v4.1-flash", "cmd": ["opencode", "run", "--model", "deepseek-v4.1-flash"]},
            {"agent": "Claude Code", "model": "claude-fable-5.2", "cmd": ["claude", "--model", "claude-fable-5.2", "-p"]},
        ],
        "prompt": f"Audit staged BA2 and plugin manifests under {_STAGING_DIR} for missing assets or FormID mismatches and output JSON.",
    },
]


def append_cleanup_log(log_path: Path, timestamp: str, report_path: Path, manifest_sha: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "jobs_benchmark_run", 0, report_path.name, str(report_path), manifest_sha])


def init_duckdb(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs_benchmarks (
            run_id VARCHAR PRIMARY KEY,
            benchmark_id VARCHAR,
            job_name VARCHAR,
            agent VARCHAR,
            model VARCHAR,
            exit_code INTEGER,
            duration_sec DOUBLE,
            output_chars INTEGER,
            output_sha256 VARCHAR,
            recorded_utc VARCHAR
        )
        """
    )


def execute_benchmarks(
    db_path: Path,
    report_path: Path,
    cleanup_log: Path,
    benchmark_filter: str,
    dry_run: bool,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    init_duckdb(con)

    all_records: list[dict] = []
    for bench in DEFAULT_BENCHMARKS:
        if benchmark_filter and benchmark_filter.lower() not in bench["benchmark_id"].lower():
            continue

        for cand in bench["candidates"]:
            run_id = f"{bench['benchmark_id']}_{cand['agent'].lower().replace(' ', '_')}_{stamp}"
            if dry_run:
                exit_code = 0
                duration_sec = 0.0
                out_text = "dry_run_skipped"
            else:
                full_cmd = [*cand["cmd"], bench["prompt"]]
                t0 = time.perf_counter()
                try:
                    proc = subprocess.run(full_cmd, capture_output=True, text=True, timeout=600)
                    exit_code = proc.returncode
                    out_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
                except Exception as exc:
                    exit_code = -1
                    out_text = str(exc)
                duration_sec = round(time.perf_counter() - t0, 4)

            out_sha = hashlib.sha256(out_text.encode("utf-8")).hexdigest().lower()
            rec = {
                "run_id": run_id,
                "benchmark_id": bench["benchmark_id"],
                "job_name": bench["job_name"],
                "agent": cand["agent"],
                "model": cand["model"],
                "exit_code": exit_code,
                "duration_sec": duration_sec,
                "output_chars": len(out_text),
                "output_sha256": out_sha,
                "recorded_utc": utc_now,
            }
            all_records.append(rec)

            if not dry_run:
                con.execute(
                    "INSERT OR REPLACE INTO jobs_benchmarks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        rec["run_id"],
                        rec["benchmark_id"],
                        rec["job_name"],
                        rec["agent"],
                        rec["model"],
                        rec["exit_code"],
                        rec["duration_sec"],
                        rec["output_chars"],
                        rec["output_sha256"],
                        rec["recorded_utc"],
                    ],
                )

    con.close()

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "dry_run": dry_run,
        "executed_trials": len(all_records),
        "trials": all_records,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(cleanup_log, utc_now, report_path, manifest_sha256)
    return envelope


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_report = str(get_path("script_library", ".") / "jobs_benchmark_report.json")
    default_log = str(get_path("tools_root", ".") / "_cleanup-log.csv")

    parser = argparse.ArgumentParser(description="Benchmark candidate agents/models for JOBS.md open questions and log to suite-index.duckdb.")
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--report", default=default_report)
    parser.add_argument("--cleanup-log", default=default_log)
    parser.add_argument("--filter", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    envelope = execute_benchmarks(
        db_path=Path(args.db),
        report_path=Path(args.report),
        cleanup_log=Path(args.cleanup_log),
        benchmark_filter=args.filter,
        dry_run=args.dry_run,
    )
    payload = envelope["payload"]
    print(f"Executed {payload['executed_trials']} benchmark trials (dry_run={payload['dry_run']}) -> {args.report}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()