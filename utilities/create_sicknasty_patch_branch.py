import argparse
import csv
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path
import duckdb

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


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
        writer.writerow([timestamp, "create_patch_branch", 0, report_path.name, str(report_path), manifest_sha])


def ensure_patch_branch(
    repo_dir: Path,
    branch_name: str,
    push_origin: bool,
) -> dict:
    code, out, _ = run_cmd(["git", "branch", "--list", branch_name], cwd=repo_dir)
    branch_exists = code == 0 and branch_name in out

    if not branch_exists:
        code, _, err = run_cmd(["git", "checkout", "-b", branch_name], cwd=repo_dir)
        if code != 0:
            return {"status": "create_failed", "error": err}
        code, _, _ = run_cmd(["git", "checkout", "main"], cwd=repo_dir)
        if code != 0:
            code, _, _ = run_cmd(["git", "checkout", "master"], cwd=repo_dir)
    else:
        code, _, _ = run_cmd(["git", "checkout", branch_name], cwd=repo_dir)
        if code != 0:
            return {"status": "checkout_failed"}

    if push_origin:
        code, _, err = run_cmd(["git", "push", "--set-upstream", "origin", branch_name], cwd=repo_dir)
        if code != 0:
            return {"status": "push_failed", "error": err}

    return {"status": "ok"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Create sicknasty-patches branch on all KCisSICKnasty forks.")
    parser.add_argument("--db", default=str(get_path("duckdb_path", "suite-index.duckdb")))
    parser.add_argument("--branch", default="sicknasty-patches")
    parser.add_argument("--cleanup-log", default=str(get_path("tools_root", ".") / "_cleanup-log.csv"))
    parser.add_argument("--push-origin", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    if not Path(args.db).is_file():
        raise FileNotFoundError(f"DuckDB database not found: {args.db}")

    con = duckdb.connect(str(args.db))
    exists = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'github_forks'"
    ).fetchone()[0]
    if not exists:
        con.close()
        raise RuntimeError("Table github_forks not found in suite-index.duckdb.")

    rows = con.execute(
        "SELECT repo_name, local_path, category FROM github_forks ORDER BY repo_name"
    ).fetchall()

    results: list[dict] = []

    for repo_name, local_path_str, category in rows:
        repo_dir = Path(local_path_str)
        if not repo_dir.is_dir():
            results.append({
                "repo_name": repo_name,
                "category": category,
                "status": "missing_local_dir",
            })
            continue

        result = ensure_patch_branch(repo_dir, args.branch, args.push_origin)
        result["repo_name"] = repo_name
        result["category"] = category
        results.append(result)

    con.close()

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "branch_name": args.branch,
        "pushed_to_origin": args.push_origin,
        "processed_count": len(results),
        "results": results,
    }

    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}

    report_path = Path(args.cleanup_log).parent / f"create_patch_branch_{utc_now.replace(':', '-')}.json"
    report_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, report_path, manifest_sha256)

    print(f"Processed {len(results)} repos -> {report_path}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()