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


def append_cleanup_log(log_path: Path, timestamp: str, repo_name: str, local_path: str, detail: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "github_fork_sync", 0, repo_name, local_path, detail])


def update_tools_json(tools_json_path: Path, fork_records: list[dict], utc_now: str, cleanup_log: Path) -> bool:
    if not tools_json_path.is_file():
        return False
    raw = json.loads(tools_json_path.read_text(encoding="utf-8-sig"))
    fork_lookup = {r["repo_name"].lower(): r for r in fork_records}
    changed = False

    if isinstance(raw, dict):
        tools_iter = raw.get("tools") if isinstance(raw.get("tools"), list) else list(raw.values())
    elif isinstance(raw, list):
        tools_iter = raw
    else:
        return False

    for entry in tools_iter:
        if not isinstance(entry, dict):
            continue
        name_key = str(entry.get("name") or entry.get("key") or "").lower()
        for r_name, f_meta in fork_lookup.items():
            if r_name in name_key or str(entry.get("path", "")).lower().startswith(f_meta["local_path"].lower()):
                if entry.get("fork_url") != f_meta["fork_url"] or entry.get("pinned_commit") != f_meta["head_commit_sha"]:
                    entry["fork_url"] = f_meta["fork_url"]
                    entry["upstream_url"] = f_meta["upstream_url"]
                    entry["pinned_commit"] = f_meta["head_commit_sha"]
                    changed = True

    if changed:
        tools_json_path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        append_cleanup_log(cleanup_log, utc_now, "tools.json", str(tools_json_path), "synced_fork_urls_and_commits")
    return changed


def sync_all_forks(
    db_path: Path,
    tools_json_path: Path,
    cleanup_log: Path,
    manifest_path: Path,
    push_fork: bool,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if not db_path.is_file():
        raise FileNotFoundError(f"DuckDB database not found: {db_path}")

    con = duckdb.connect(str(db_path))
    table_exists = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'github_forks'"
    ).fetchone()[0]
    if not table_exists:
        con.close()
        raise RuntimeError("Table github_forks does not exist in suite-index.duckdb; run fork_essential_repos.py first.")

    rows = con.execute(
        "SELECT repo_name, local_path, upstream_url, fork_url, head_commit_sha, category FROM github_forks ORDER BY repo_name"
    ).fetchall()

    sync_results: list[dict] = []
    for repo_name, local_path_str, upstream_url, fork_url, old_sha, category in rows:
        repo_dir = Path(local_path_str)
        if not repo_dir.is_dir():
            sync_results.append(
                {
                    "repo_name": repo_name,
                    "local_path": local_path_str,
                    "status": "missing_local_dir",
                    "head_commit_sha": old_sha,
                }
            )
            continue

        _, status_porcelain, _ = run_cmd(["git", "status", "--porcelain"], cwd=repo_dir)
        is_dirty = bool(status_porcelain)
        fetch_code, _, fetch_err = run_cmd(["git", "fetch", "upstream", "--tags"], cwd=repo_dir)
        _, new_head_sha, _ = run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_dir)
        _, branch_name, _ = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_dir)

        ahead_behind = ""
        for candidate_ref in ("upstream/main", "upstream/master"):
            ab_code, ab_out, _ = run_cmd(["git", "rev-list", "--left-right", "--count", f"HEAD...{candidate_ref}"], cwd=repo_dir)
            if ab_code == 0 and ab_out:
                ahead_behind = f"{candidate_ref}:{ab_out.replace(chr(9), '/')}"
                break

        push_status = "skipped"
        if push_fork and not is_dirty and branch_name and branch_name != "HEAD":
            p_code, _, p_err = run_cmd(["git", "push", "origin", branch_name], cwd=repo_dir)
            push_status = "pushed" if p_code == 0 else f"push_failed:{p_err}"

        sync_status = "fetched_clean" if fetch_code == 0 else f"fetch_error:{fetch_err}"
        if is_dirty:
            sync_status += "|dirty_working_tree"

        con.execute(
            "UPDATE github_forks SET head_commit_sha = ?, status = ?, forked_utc = ? WHERE repo_name = ?",
            [new_head_sha, sync_status, utc_now, repo_name],
        )
        append_cleanup_log(cleanup_log, utc_now, repo_name, local_path_str, f"{sync_status}|{ahead_behind}")

        sync_results.append(
            {
                "repo_name": repo_name,
                "local_path": local_path_str,
                "upstream_url": upstream_url,
                "fork_url": fork_url,
                "category": category,
                "branch": branch_name,
                "head_commit_sha": new_head_sha,
                "ahead_behind_upstream": ahead_behind,
                "dirty_working_tree": is_dirty,
                "push_status": push_status,
                "status": sync_status,
            }
        )

    con.close()
    tools_updated = update_tools_json(tools_json_path, sync_results, utc_now, cleanup_log)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "synced_repo_count": len(sync_results),
        "tools_json_updated": tools_updated,
        "repositories": sync_results,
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

    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_tools_json = str(get_path("outputs_root", ".") / "tools.json")
    default_log = str(get_path("tools_root", ".") / "_cleanup-log.csv")
    default_manifest = str(get_path("script_library", ".") / "github_fork_sync_manifest.json")

    parser = argparse.ArgumentParser(description="Fetch upstream updates across forked KCisSICKnasty repositories and sync tools.json.")
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--tools-json", default=default_tools_json)
    parser.add_argument("--cleanup-log", default=default_log)
    parser.add_argument("--manifest", default=default_manifest)
    parser.add_argument("--push-fork", action="store_true")
    args = parser.parse_args()

    envelope = sync_all_forks(
        db_path=Path(args.db),
        tools_json_path=Path(args.tools_json),
        cleanup_log=Path(args.cleanup_log),
        manifest_path=Path(args.manifest),
        push_fork=args.push_fork,
    )
    payload = envelope["payload"]
    print(f"Synced {payload['synced_repo_count']} forked repositories (tools_json_updated={payload['tools_json_updated']})")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()