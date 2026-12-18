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
        writer.writerow([timestamp, "benchmark_comparison_report", 0, report_path.name, str(report_path), manifest_sha])


def query_benchmarks(db_path: Path) -> list[dict]:
    con = duckdb.connect(str(db_path), read_only=True)
    rows = con.execute(
        """
        SELECT benchmark_id, job_name, agent, model, exit_code, duration_sec, output_chars, output_sha256
        FROM jobs_benchmarks
        ORDER BY benchmark_id, job_name, agent, model
        """
    ).fetchall()
    con.close()
    return [
        {
            "benchmark_id": r[0],
            "job_name": r[1],
            "agent": r[2],
            "model": r[3],
            "exit_code": r[4],
            "duration_sec": r[5],
            "output_chars": r[6],
            "output_sha256": r[7],
        }
        for r in rows
    ]


def compute_stats(rows: list[dict]) -> dict:
    from collections import defaultdict
    grouped = defaultdict(list)
    for r in rows:
        key = (r["benchmark_id"], r["job_name"], r["agent"], r["model"])
        grouped[key].append(r)

    stats = {}
    for key, trials in grouped.items():
        benchmark_id, job_name, agent, model = key
        total = len(trials)
        passed = sum(1 for t in trials if t["exit_code"] == 0)
        durations = [t["duration_sec"] for t in trials]
        outputs = [t["output_chars"] for t in trials]
        stats[key] = {
            "benchmark_id": benchmark_id,
            "job_name": job_name,
            "agent": agent,
            "model": model,
            "trial_count": total,
            "pass_rate": passed / total if total else 0.0,
            "mean_duration": sum(durations) / total if total else 0.0,
            "min_duration": min(durations) if durations else 0.0,
            "max_duration": max(durations) if durations else 0.0,
            "mean_output_chars": sum(outputs) / total if total else 0.0,
        }
    return stats


def compute_comparisons(stats: dict) -> list[dict]:
    comparisons = []
    benchmarks = {}
    for key, val in stats.items():
        bm = (val["benchmark_id"], val["job_name"])
        if bm not in benchmarks:
            benchmarks[bm] = []
        benchmarks[bm].append(val)

    for bm, variants in benchmarks.items():
        if len(variants) < 2:
            continue
        for i in range(len(variants)):
            for j in range(i + 1, len(variants)):
                a = variants[i]
                b = variants[j]
                if a["mean_duration"] > 0 and b["mean_duration"] > 0:
                    speedup = a["mean_duration"] / b["mean_duration"] if b["mean_duration"] < a["mean_duration"] else b["mean_duration"] / a["mean_duration"]
                    faster = a if a["mean_duration"] < b["mean_duration"] else b
                    slower = b if a["mean_duration"] < b["mean_duration"] else a
                    output_delta = faster["mean_output_chars"] - slower["mean_output_chars"]
                    comparisons.append({
                        "benchmark_id": bm[0],
                        "job_name": bm[1],
                        "faster_agent": faster["agent"],
                        "faster_model": faster["model"],
                        "slower_agent": slower["agent"],
                        "slower_model": slower["model"],
                        "speedup_ratio": round(speedup, 4),
                        "faster_mean_duration": faster["mean_duration"],
                        "slower_mean_duration": slower["mean_duration"],
                        "output_chars_delta": round(output_delta, 2),
                    })
    return comparisons


def print_comparison_table(comparisons: list[dict]) -> None:
    if not comparisons:
        print("No head-to-head comparisons available (need at least 2 agents per benchmark)")
        return
    print("\n=== Benchmark Head-to-Head Comparison ===")
    print(f"{'Benchmark':<45} {'Faster':<30} {'Slower':<30} {'Speedup':>8} {'Out Δ':>10}")
    print("-" * 125)
    for c in comparisons:
        bm_label = f"{c['benchmark_id']} ({c['job_name']})"
        faster_label = f"{c['faster_agent']} / {c['faster_model']}"
        slower_label = f"{c['slower_agent']} / {c['slower_model']}"
        print(f"{bm_label:<45} {faster_label:<30} {slower_label:<30} {c['speedup_ratio']:>8.2f}x {c['output_chars_delta']:>10.0f}")
    print()


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_out = str(get_path("script_library", ".") / "jobs_benchmark_comparison.json")
    default_log = str(get_path("tools_root", ".") / "_cleanup-log.csv")

    parser = argparse.ArgumentParser(description="Generate head-to-head benchmark comparison report.")
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--out-json", default=default_out)
    parser.add_argument("--cleanup-log", default=default_log)
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    rows = query_benchmarks(Path(args.db))
    stats = compute_stats(rows)
    comparisons = compute_comparisons(stats)

    print_comparison_table(comparisons)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "total_trials": len(rows),
        "aggregate_stats": list(stats.values()),
        "comparisons": comparisons,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, Path(args.out_json), manifest_sha256)
    print(f"Report written to {args.out_json}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()