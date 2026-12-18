import argparse
import csv
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
import duckdb

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


HIGH_RISK_FILE_REGEX = re.compile(
    r"(CMakeLists\.txt|xmake\.lua|vcpkg\.json|\.csproj|FormID|TESForm|TESFile|Relocation|VersionDb|Offsets|Subrecord|Record|Plugin|GameData|BSStream|NiNode|Paper|Papyrus)",
    re.IGNORECASE,
)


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
        writer.writerow([timestamp, "upstream_diff_scan", 0, report_path.name, str(report_path), manifest_sha])


def resolve_upstream_ref(repo_dir: Path) -> str:
    for ref in ("upstream/main", "upstream/master", "upstream/HEAD"):
        code, _, _ = run_cmd(["git", "rev-parse", "--verify", ref], cwd=repo_dir)
        if code == 0:
            return ref
    return ""


def scan_repository_diffs(
    db_path: Path,
    report_path: Path,
    cleanup_log: Path,
    fetch_first: bool,
    fail_on_conflicts: bool,
) -> tuple[dict, bool]:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if not db_path.is_file():
        raise FileNotFoundError(f"DuckDB database not found: {db_path}")

    con = duckdb.connect(str(db_path))
    exists = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'github_forks'"
    ).fetchone()[0]
    if not exists:
        con.close()
        raise RuntimeError("Table github_forks not found in suite-index.duckdb.")

    con.execute(
        """
        CREATE TABLE IF NOT EXISTS github_upstream_audits (
            repo_name VARCHAR PRIMARY KEY,
            upstream_ref VARCHAR,
            ahead_count INTEGER,
            behind_count INTEGER,
            merge_conflict_risk BOOLEAN,
            high_risk_changed_files INTEGER,
            risk_level VARCHAR,
            scanned_utc VARCHAR
        )
        """
    )

    rows = con.execute(
        "SELECT repo_name, local_path, category, head_commit_sha FROM github_forks ORDER BY repo_name"
    ).fetchall()

    repo_reports: list[dict] = []
    any_conflict_risk = False

    for repo_name, local_path_str, category, head_sha in rows:
        repo_dir = Path(local_path_str)
        if not repo_dir.is_dir():
            repo_reports.append(
                {
                    "repo_name": repo_name,
                    "local_path": local_path_str,
                    "category": category,
                    "status": "missing_local_dir",
                    "risk_level": "high",
                }
            )
            any_conflict_risk = True
            continue

        if fetch_first:
            run_cmd(["git", "fetch", "upstream", "--tags"], cwd=repo_dir)

        upstream_ref = resolve_upstream_ref(repo_dir)
        if not upstream_ref:
            repo_reports.append(
                {
                    "repo_name": repo_name,
                    "local_path": local_path_str,
                    "category": category,
                    "status": "no_upstream_branch_ref",
                    "risk_level": "medium",
                }
            )
            continue

        ab_code, ab_out, _ = run_cmd(["git", "rev-list", "--left-right", "--count", f"HEAD...{upstream_ref}"], cwd=repo_dir)
        ahead_count = 0
        behind_count = 0
        if ab_code == 0 and ab_out:
            parts = ab_out.split()
            if len(parts) == 2:
                ahead_count = int(parts[0])
                behind_count = int(parts[1])

        diff_code, diff_files_raw, _ = run_cmd(["git", "diff", "--name-only", f"HEAD..{upstream_ref}"], cwd=repo_dir)
        changed_files = [line.strip() for line in diff_files_raw.splitlines() if line.strip()] if diff_code == 0 else []
        high_risk_files = [f for f in changed_files if HIGH_RISK_FILE_REGEX.search(f)]

        merge_conflict_risk = False
        if ahead_count > 0 and behind_count > 0:
            mt_code, mt_out, _ = run_cmd(["git", "merge-tree", "--write-tree", "HEAD", upstream_ref], cwd=repo_dir)
            if mt_code != 0 or "CONFLICT" in mt_out:
                merge_conflict_risk = True

        if merge_conflict_risk:
            risk_level = "high"
            any_conflict_risk = True
        elif len(high_risk_files) > 0:
            risk_level = "medium"
        else:
            risk_level = "low"

        con.execute(
            "INSERT OR REPLACE INTO github_upstream_audits VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                repo_name,
                upstream_ref,
                ahead_count,
                behind_count,
                merge_conflict_risk,
                len(high_risk_files),
                risk_level,
                utc_now,
            ],
        )

        repo_reports.append(
            {
                "repo_name": repo_name,
                "local_path": local_path_str,
                "category": category,
                "head_commit_sha": head_sha,
                "upstream_ref": upstream_ref,
                "ahead_commits": ahead_count,
                "behind_commits": behind_count,
                "merge_conflict_risk": merge_conflict_risk,
                "total_upstream_changed_files": len(changed_files),
                "high_risk_files": high_risk_files,
                "risk_level": risk_level,
            }
        )

    con.close()

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "scanned_count": len(repo_reports),
        "conflict_risk_detected": any_conflict_risk,
        "repositories": repo_reports,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(cleanup_log, utc_now, report_path, manifest_sha256)
    return envelope, any_conflict_risk


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan upstream commits against KCisSICKnasty forks for merge conflicts and ABI/header drift.")
    parser.add_argument("--db", default=str(get_path("duckdb_path", "suite-index.duckdb")))
    parser.add_argument("--report", default=str(get_path("script_library", ".") / "upstream_diff_audit.json"))
    parser.add_argument("--cleanup-log", default=str(get_path("tools_root", ".") / "_cleanup-log.csv"))
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--fail-on-conflicts", action="store_true")
    args = parser.parse_args()

    envelope, any_conflict = scan_repository_diffs(
        db_path=Path(args.db),
        report_path=Path(args.report),
        cleanup_log=Path(args.cleanup_log),
        fetch_first=args.fetch,
        fail_on_conflicts=args.fail_on_conflicts,
    )
    payload = envelope["payload"]
    print(f"Scanned {payload['scanned_count']} forked repos (conflict_risk={payload['conflict_risk_detected']}) -> {args.report}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")
    if args.fail_on_conflicts and any_conflict:
        raise SystemExit(1)


if __name__ == "__main__":
    main()