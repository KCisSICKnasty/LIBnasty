import argparse
import csv
import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path
import duckdb


MARKER_START = "<!-- BEGIN CANONICAL JOBS.MD ROUTING -->"
MARKER_END = "<!-- END CANONICAL JOBS.MD ROUTING -->"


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
        writer.writerow([timestamp, "sync_jobs_routing", 0, target_path.name, str(target_path), backup_path])


def load_jobs_rows(jobs_csv_path: Path, jobs_md_path: Path) -> list[dict]:
    rows: list[dict] = []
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
        if rows:
            return rows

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


def render_routing_markdown(rows: list[dict], jobs_md_path: Path, jobs_csv_path: Path, cleanup_log: Path) -> str:
    agents_dir = jobs_md_path.parent
    out = [
        MARKER_START,
        "## Canonical Multi-Agent Routing Directive (`JOBS.md` & `registry\\jobs.csv`)",
        "",
        f"- **Authoritative Tool Source:** `{jobs_csv_path}`",
        f"- **Authoritative Context Source:** `{jobs_md_path}`",
        f"- **Discovery Commands:** Run `{agents_dir / 'tools' / 'route.cmd'} \"<job>\"` or `{agents_dir / 'tools' / 'find.cmd'}` before starting any task.",
        f"- **Handoff Protocol:** If the active agent/model does not match the winning row below, write a Markdown handoff in `{agents_dir / 'handoffs'}` instead of executing with mismatched MCPs or tools.",
        f"- **Update Rule:** Modify rows only after an empirical `tested` or `measured` run on this machine, appending a dated entry to `JOBS.md` and logging mutations to `{cleanup_log}`.",
        "",
        "| Job | Agent | Model | Skill | Tool / plugin | Basis |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in rows:
        out.append(f"| {r['job']} | {r['agent']} | {r['model']} | {r['skill']} | {r['tool']} | {r['basis']} |")
    out.append(MARKER_END)
    return "\n".join(out) + "\n"


def upsert_markdown_target(target_path: Path, block_text: str, utc_now: str, cleanup_log: Path) -> dict:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    bak_ref = ""
    existing = ""
    if target_path.is_file():
        existing = target_path.read_text(encoding="utf-8-sig")
        bak_path = target_path.with_suffix(target_path.suffix + ".bak")
        shutil.copy2(target_path, bak_path)
        bak_ref = str(bak_path)

    if MARKER_START in existing and MARKER_END in existing:
        before = existing.split(MARKER_START, 1)[0].rstrip()
        after = existing.split(MARKER_END, 1)[1].lstrip()
        parts = [p for p in (before, block_text.strip(), after) if p]
        final_text = "\n\n".join(parts) + "\n"
    else:
        base = existing.rstrip()
        final_text = f"{base}\n\n{block_text}" if base else block_text

    target_path.write_text(final_text, encoding="utf-8")
    append_cleanup_log(cleanup_log, utc_now, target_path, bak_ref)
    return {
        "target_path": str(target_path),
        "backup_path": bak_ref,
        "sha256": compute_sha256(target_path),
    }


def index_jobs_duckdb(db_path: Path, rows: list[dict], utc_now: str) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_job_routes (
            job VARCHAR PRIMARY KEY,
            agent VARCHAR,
            model VARCHAR,
            skill VARCHAR,
            tool VARCHAR,
            why VARCHAR,
            basis VARCHAR,
            synced_utc VARCHAR
        )
        """
    )
    for r in rows:
        con.execute(
            "INSERT OR REPLACE INTO agent_job_routes VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [r["job"], r["agent"], r["model"], r["skill"], r["tool"], r["why"], r["basis"], utc_now],
        )
    con.close()


def sync_routing_files(
    jobs_md_path: Path,
    jobs_csv_path: Path,
    workspace_root: Path,
    user_home: Path,
    db_path: Path,
    cleanup_log: Path,
    manifest_path: Path,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    rows = load_jobs_rows(jobs_csv_path, jobs_md_path)
    if not rows:
        raise RuntimeError(f"No routing rows parsed from {jobs_csv_path} or {jobs_md_path}")

    block_md = render_routing_markdown(rows, jobs_md_path, jobs_csv_path, cleanup_log)
    targets = [
        workspace_root / "AGENTS.md",
        workspace_root / "CLAUDE.md",
        user_home / ".claude" / "CLAUDE.md",
        workspace_root / ".kiro" / "steering" / "jobs-routing.md",
        workspace_root / ".gemini" / "GEMINI.md",
    ]

    synced_targets = [upsert_markdown_target(t, block_md, utc_now, cleanup_log) for t in targets]
    index_jobs_duckdb(db_path, rows, utc_now)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "jobs_md_path": str(jobs_md_path),
        "jobs_csv_path": str(jobs_csv_path),
        "route_count": len(rows),
        "synced_targets": synced_targets,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return envelope


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    script_lib = get_path("script_library", ".")
    outputs_root = get_path("outputs_root", ".")
    tools_root = get_path("tools_root", ".")
    agents_dir = Path(os.environ.get("LIBNASTY_AGENTS_DIR", str(script_lib.parent / "Agents")))

    parser = argparse.ArgumentParser(description="Inject JOBS.md and registry\\jobs.csv routing into AGENTS.md, CLAUDE.md, .kiro, and .gemini.")
    parser.add_argument("--jobs-md", default=str(agents_dir / "JOBS.md"))
    parser.add_argument("--jobs-csv", default=str(agents_dir / "registry" / "jobs.csv"))
    parser.add_argument("--workspace", default=str(outputs_root))
    parser.add_argument("--user-home", default=os.path.expanduser("~"))
    parser.add_argument("--db", default=str(get_path("duckdb_path", "suite-index.duckdb")))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--manifest", default=str(script_lib / "jobs_routing_sync_manifest.json"))
    args = parser.parse_args()

    envelope = sync_routing_files(
        jobs_md_path=Path(args.jobs_md),
        jobs_csv_path=Path(args.jobs_csv),
        workspace_root=Path(args.workspace),
        user_home=Path(args.user_home),
        db_path=Path(args.db),
        cleanup_log=Path(args.cleanup_log),
        manifest_path=Path(args.manifest),
    )
    payload = envelope["payload"]
    print(f"Synced {payload['route_count']} job routes across {len(payload['synced_targets'])} agent instruction files")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()