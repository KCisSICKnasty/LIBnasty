import argparse
import csv
import datetime
import hashlib
import json
import shutil
import subprocess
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
        writer.writerow([timestamp, "jobs_promotion_update", 0, target_path.name, str(target_path), backup_path])


def load_jobs_csv(jobs_csv_path: Path) -> list[dict]:
    rows = []
    if jobs_csv_path.is_file():
        with jobs_csv_path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            for raw_row in reader:
                norm = {k.strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
                job_name = norm.get("job") or norm.get("task") or ""
                if job_name:
                    rows.append(
                        {
                            "job": job_name,
                            "agent": norm.get("agent", ""),
                            "model": norm.get("model", ""),
                            "skill": norm.get("skill", ""),
                            "tool": norm.get("tool") or norm.get("tool / plugin") or "",
                            "why": norm.get("why", ""),
                            "basis": norm.get("basis", ""),
                        }
                    )
    return rows


def load_jobs_md_rows(jobs_md_path: Path) -> list[dict]:
    rows = []
    if jobs_md_path.is_file():
        lines = jobs_md_path.read_text(encoding="utf-8-sig").splitlines()
        in_table = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("| Job |"):
                in_table = True
                continue
            if in_table:
                if stripped.startswith("| ---"):
                    continue
                if not stripped.startswith("|"):
                    break
                parts = [p.strip() for p in stripped.strip("|").split("|")]
                if len(parts) >= 7:
                    rows.append(
                        {
                            "job": parts[0],
                            "agent": parts[1],
                            "model": parts[2],
                            "skill": parts[3],
                            "tool": parts[4],
                            "why": parts[5],
                            "basis": parts[6],
                        }
                    )
    return rows


def write_jobs_csv(jobs_csv_path: Path, rows: list[dict]) -> None:
    fieldnames = ["Job", "Agent", "Model", "Skill", "Tool / plugin", "Why", "Basis"]
    with jobs_csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "Job": r["job"],
                    "Agent": r["agent"],
                    "Model": r["model"],
                    "Skill": r["skill"],
                    "Tool / plugin": r["tool"],
                    "Why": r["why"],
                    "Basis": r["basis"],
                }
            )


def write_jobs_md_table(jobs_md_path: Path, rows: list[dict]) -> str:
    lines = jobs_md_path.read_text(encoding="utf-8-sig").splitlines()
    in_table = False
    table_start = -1
    table_end = -1
    for i, line in enumerate(lines):
        if line.strip().startswith("| Job |"):
            in_table = True
            table_start = i
            continue
        if in_table:
            if line.strip().startswith("| ---"):
                continue
            if not line.strip().startswith("|"):
                table_end = i
                break
    if table_end == -1:
        table_end = len(lines)

    header = lines[:table_start]
    footer = lines[table_end:]

    new_table = [
        "| Job | Agent | Model | Skill | Tool / plugin | Why | Basis |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in rows:
        new_table.append(f"| {r['job']} | {r['agent']} | {r['model']} | {r['skill']} | {r['tool']} | {r['why']} | {r['basis']} |")

    new_lines = header + new_table + footer
    return "\n".join(new_lines) + "\n"


def append_decision_log(jobs_md_path: Path, promotions: list[dict], utc_now: str) -> str:
    date_str = utc_now[:10]
    log_entry = [f"### {date_str} — empirical benchmark promotion"]
    for p in promotions:
        log_entry.append(f"- **Job:** {p['job']}")
        log_entry.append(f"  - **Old:** {p['old_agent']} / {p['old_model']}")
        log_entry.append(f"  - **New:** {p['new_agent']} / {p['new_model']}")
        log_entry.append(f"  - **Evidence:** {p['evidence']}")
    log_entry.append("")

    content = jobs_md_path.read_text(encoding="utf-8-sig")
    if "## Decision log" in content:
        parts = content.split("## Decision log", 1)
        new_content = parts[0] + "## Decision log\n\n" + "\n".join(log_entry) + "\n" + parts[1]
    else:
        new_content = content.rstrip() + "\n\n## Decision log\n\n" + "\n".join(log_entry) + "\n"

    jobs_md_path.write_text(new_content, encoding="utf-8")
    return new_content


def query_benchmark_winners(db_path: Path) -> list[dict]:
    con = duckdb.connect(str(db_path), read_only=True)
    rows = con.execute(
        """
        SELECT benchmark_id, job_name, agent, model, duration_sec, output_sha256
        FROM jobs_benchmarks
        WHERE exit_code = 0 AND output_sha256 != '' AND output_sha256 IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (PARTITION BY benchmark_id, job_name ORDER BY duration_sec) = 1
        ORDER BY benchmark_id, duration_sec
        """
    ).fetchall()
    con.close()

    winners = []
    for bench_id, job_name, agent, model, min_duration, evidence_sha in rows:
        winners.append(
            {
                "benchmark_id": bench_id,
                "job_name": job_name,
                "agent": agent,
                "model": model,
                "duration_sec": min_duration,
                "evidence_sha256": evidence_sha,
            }
        )
    return winners


def match_and_update(
    csv_rows: list[dict],
    md_rows: list[dict],
    winners: list[dict],
) -> tuple[list[dict], list[dict], list[dict]]:
    csv_map = {r["job"].lower(): r for r in csv_rows}
    md_map = {r["job"].lower(): r for r in md_rows}

    promotions = []
    updated_csv = []
    updated_md = []

    for w in winners:
        job_key = w["job_name"].lower()
        if job_key not in csv_map:
            continue

        old_csv = csv_map[job_key]
        old_md = md_map.get(job_key)

        if old_csv["agent"] == w["agent"] and old_csv["model"] == w["model"]:
            continue

        csv_map[job_key]["agent"] = w["agent"]
        csv_map[job_key]["model"] = w["model"]
        csv_map[job_key]["basis"] = "measured"
        updated_csv.append(csv_map[job_key])

        if old_md:
            old_md["agent"] = w["agent"]
            old_md["model"] = w["model"]
            old_md["basis"] = "measured"
            updated_md.append(old_md)

        promotions.append(
            {
                "job": w["job_name"],
                "old_agent": old_csv["agent"],
                "old_model": old_csv["model"],
                "new_agent": w["agent"],
                "new_model": w["model"],
                "evidence": f"duration_sec={w['duration_sec']:.4f}",
                "benchmark_id": w["benchmark_id"],
                "evidence_sha256": w["evidence_sha256"],
                "measured_duration_sec": w["duration_sec"],
            }
        )

    return list(csv_map.values()), list(md_map.values()), promotions


def backup_file(path: Path) -> Path:
    bak = path.with_suffix(path.suffix + ".bak")
    shutil.copy2(path, bak)
    return bak


def write_mossy_lesson(lesson_dir: Path, promotion: dict, utc_now: str) -> tuple[Path, str]:
    lesson_dir.mkdir(parents=True, exist_ok=True)
    stamp = utc_now.replace(":", "-").replace(".", "-")
    lesson_path = lesson_dir / f"mossy_lesson_proposal_{stamp}.json"
    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "topic": "multi-agent-fo4-routing",
        "job_name": promotion["job"],
        "old_pick": f"{promotion['old_agent']} / {promotion['old_model']}",
        "new_pick": f"{promotion['new_agent']} / {promotion['new_model']}",
        "measured_duration_sec": promotion["measured_duration_sec"],
        "benchmark_id": promotion["benchmark_id"],
        "evidence_sha256": promotion["evidence_sha256"],
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    lesson_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return lesson_path, manifest_sha256


def run_sync_jobs_routing(sync_script: Path) -> dict:
    result = subprocess.run(
        ["py", "-3", str(sync_script)],
        capture_output=True,
        text=True,
    )
    return {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}


def main() -> None:
    import os
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    script_lib = get_path("script_library", ".")
    tools_root = get_path("tools_root", ".")
    agents_dir = Path(os.environ.get("LIBNASTY_AGENTS_DIR", str(script_lib.parent / "Agents")))

    parser = argparse.ArgumentParser(description="Promote benchmark winners into JOBS.md and registry\\jobs.csv with Mossy lesson proposals.")
    parser.add_argument("--db", default=str(get_path("duckdb_path", "suite-index.duckdb")))
    parser.add_argument("--jobs-csv", default=str(agents_dir / "registry" / "jobs.csv"))
    parser.add_argument("--jobs-md", default=str(agents_dir / "JOBS.md"))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--manifest", default=str(script_lib / "jobs_promotion_manifest.json"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    csv_rows = load_jobs_csv(Path(args.jobs_csv))
    md_rows = load_jobs_md_rows(Path(args.jobs_md))
    winners = query_benchmark_winners(Path(args.db))

    updated_csv_rows, updated_md_rows, promotions = match_and_update(csv_rows, md_rows, winners)

    lesson_proposals = []

    if not promotions:
        print("No promotions from benchmarks.")
        payload = {
            "schema_version": "1.0.0",
            "generated_utc": utc_now,
            "promotions": [],
            "csv_updated": False,
            "md_updated": False,
            "sync_result": None,
            "lesson_proposals": [],
        }
    else:
        if not args.dry_run:
            csv_bak = backup_file(Path(args.jobs_csv))
            md_bak = backup_file(Path(args.jobs_md))
            append_cleanup_log(Path(args.cleanup_log), utc_now, Path(args.jobs_csv), str(csv_bak))
            append_cleanup_log(Path(args.cleanup_log), utc_now, Path(args.jobs_md), str(md_bak))

            write_jobs_csv(Path(args.jobs_csv), updated_csv_rows)
            new_md_content = write_jobs_md_table(Path(args.jobs_md), updated_md_rows)
            Path(args.jobs_md).write_text(new_md_content, encoding="utf-8")
            append_decision_log(Path(args.jobs_md), promotions, utc_now)

            lesson_dir = script_lib
            for p in promotions:
                lesson_path, lesson_sha = write_mossy_lesson(lesson_dir, p, utc_now)
                append_cleanup_log(Path(args.cleanup_log), utc_now, lesson_path, lesson_sha)
                lesson_proposals.append({
                    "path": str(lesson_path),
                    "sha256": lesson_sha,
                    "job": p["job"],
                })

            sync_result = run_sync_jobs_routing(Path(__file__).resolve().parent / "sync_jobs_routing.py")
        else:
            sync_result = {"returncode": 0, "stdout": "dry_run_skipped", "stderr": ""}

        payload = {
            "schema_version": "1.0.0",
            "generated_utc": utc_now,
            "promotions": promotions,
            "csv_updated": not args.dry_run,
            "md_updated": not args.dry_run,
            "sync_result": sync_result,
            "lesson_proposals": lesson_proposals,
        }

    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.manifest).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    print(f"Promotions: {len(promotions)} -> {args.manifest}")
    print(f"Manifest SHA-256: {manifest_sha256}")
    for lp in lesson_proposals:
        print(f"  Lesson: {lp['path']} (SHA-256: {lp['sha256']})")


if __name__ == "__main__":
    main()