import argparse
import csv
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path
import duckdb


ESSENTIAL_CATEGORIES = {
    "f4se_sdk": re.compile(r"(commonlibf4|f4se|xse|addresslib|pluginpreloader)", re.IGNORECASE),
    "plugin_mesh_voice": re.compile(r"(mutagen|pynifly|xvasynth|qwen3-tts|whisperx|kokoro|papyrus|champollion|xedit|fo4edit)", re.IGNORECASE),
    "agent_mcp": re.compile(r"(mcp-server-duckdb|blender-mcp|fs-watcher-mcp|agentcreationkit|mantella|opencode|kilo)", re.IGNORECASE),
}

SKIP_REPOS = re.compile(r"(spdlog|fmt|nlohmann|simpleini|minhook|detours|zlib|lz4)", re.IGNORECASE)


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def append_cleanup_log(log_path: Path, timestamp: str, repo_name: str, local_path: str, fork_url: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "github_fork_reanchor", 0, repo_name, local_path, fork_url])


def run_cmd(cmd: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def parse_github_slug(remote_url: str) -> tuple[str, str] | None:
    cleaned = remote_url.strip()
    match = re.search(r"github\.com[:/]([^/]+)/([^/.]+)(?:\.git)?$", cleaned, re.IGNORECASE)
    if not match:
        return None
    return match.group(1), match.group(2)


def classify_repo(repo_name: str, include_set: set[str]) -> str | None:
    if repo_name.lower() in include_set:
        return "explicit_include"
    if SKIP_REPOS.search(repo_name):
        return None
    for cat, pattern in ESSENTIAL_CATEGORIES.items():
        if pattern.search(repo_name):
            return cat
    return None


def discover_git_repos(roots: list[Path]) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        if (root / ".git").exists():
            found.append(root)
        for child in sorted(root.iterdir()):
            if child.is_dir() and (child / ".git").exists():
                found.append(child)
    return found


def record_forks_duckdb(db_path: Path, rows: list[dict]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS github_forks (
            repo_name VARCHAR PRIMARY KEY,
            local_path VARCHAR,
            upstream_url VARCHAR,
            fork_url VARCHAR,
            head_commit_sha VARCHAR,
            category VARCHAR,
            status VARCHAR,
            forked_utc VARCHAR
        )
        """
    )
    for row in rows:
        con.execute(
            "INSERT OR REPLACE INTO github_forks VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                row["repo_name"],
                row["local_path"],
                row["upstream_url"],
                row["fork_url"],
                row["head_commit_sha"],
                row["category"],
                row["status"],
                row["forked_utc"],
            ],
        )
    con.close()


def fork_essential_repositories(
    roots: list[Path],
    github_owner: str,
    include_list: list[str],
    db_path: Path,
    cleanup_log: Path,
    manifest_path: Path,
    dry_run: bool,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if not dry_run:
        auth_code, _, auth_err = run_cmd(["gh", "auth", "status"])
        if auth_code != 0:
            raise RuntimeError(f"gh CLI authentication check failed: {auth_err}")

    include_set = {item.strip().lower() for item in include_list if item.strip()}
    repos = discover_git_repos(roots)
    processed_rows: list[dict] = []
    skipped_repos: list[dict] = []

    for repo_dir in repos:
        code_up, upstream_out, _ = run_cmd(["git", "remote", "get-url", "upstream"], cwd=repo_dir)
        code_or, origin_out, _ = run_cmd(["git", "remote", "get-url", "origin"], cwd=repo_dir)
        raw_url = upstream_out if code_up == 0 and upstream_out else origin_out
        if not raw_url:
            skipped_repos.append({"local_path": str(repo_dir), "reason": "no_git_remote"})
            continue

        slug = parse_github_slug(raw_url)
        if not slug:
            skipped_repos.append({"local_path": str(repo_dir), "remote": raw_url, "reason": "non_github_remote"})
            continue

        orig_owner, orig_repo = slug
        category = classify_repo(orig_repo, include_set) or classify_repo(repo_dir.name, include_set)
        if not category:
            skipped_repos.append({"local_path": str(repo_dir), "repo": f"{orig_owner}/{orig_repo}", "reason": "non_essential_category"})
            continue

        _, head_sha, _ = run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_dir)
        fork_url = f"https://github.com/{github_owner}/{orig_repo}.git"
        upstream_url = f"https://github.com/{orig_owner}/{orig_repo}.git"

        if orig_owner.lower() == github_owner.lower():
            status = "already_owned_by_target"
        elif dry_run:
            status = "dry_run_candidate"
        else:
            f_code, _, f_err = run_cmd(["gh", "repo", "fork", f"{orig_owner}/{orig_repo}", "--clone=false"])
            if f_code != 0 and "already exists" not in f_err.lower():
                status = f"fork_failed: {f_err}"
            else:
                if code_up != 0:
                    if code_or == 0:
                        run_cmd(["git", "remote", "rename", "origin", "upstream"], cwd=repo_dir)
                    else:
                        run_cmd(["git", "remote", "add", "upstream", upstream_url], cwd=repo_dir)
                else:
                    run_cmd(["git", "remote", "set-url", "upstream", upstream_url], cwd=repo_dir)

                check_or, _, _ = run_cmd(["git", "remote", "get-url", "origin"], cwd=repo_dir)
                if check_or == 0:
                    run_cmd(["git", "remote", "set-url", "origin", fork_url], cwd=repo_dir)
                else:
                    run_cmd(["git", "remote", "add", "origin", fork_url], cwd=repo_dir)

                run_cmd(["git", "fetch", "upstream", "--tags"], cwd=repo_dir)
                append_cleanup_log(cleanup_log, utc_now, orig_repo, str(repo_dir), fork_url)
                status = "forked_and_reanchored"

        processed_rows.append(
            {
                "repo_name": orig_repo,
                "local_path": str(repo_dir),
                "upstream_url": upstream_url,
                "fork_url": fork_url,
                "head_commit_sha": head_sha,
                "category": category,
                "status": status,
                "forked_utc": utc_now,
            }
        )

    if not dry_run and processed_rows:
        record_forks_duckdb(db_path, processed_rows)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "github_owner": github_owner,
        "dry_run": dry_run,
        "scanned_repo_count": len(repos),
        "essential_fork_count": len(processed_rows),
        "skipped_count": len(skipped_repos),
        "forks": processed_rows,
        "skipped": skipped_repos,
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
    tools_root = get_path("tools_root", ".")
    default_roots = [str(script_lib), str(script_lib.parent / "Resource Library"), str(tools_root)]
    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_log = str(tools_root / "_cleanup-log.csv")
    default_manifest = str(script_lib / "github_forks_manifest.json")

    parser = argparse.ArgumentParser(description="Fork essential Fallout 4 and AI toolchain repos to KCisSICKnasty and re-anchor git remotes.")
    parser.add_argument("--roots", nargs="+", default=default_roots)
    parser.add_argument("--github-owner", default="KCisSICKnasty")
    parser.add_argument("--include-list", nargs="*", default=[])
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--cleanup-log", default=default_log)
    parser.add_argument("--manifest", default=default_manifest)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    envelope = fork_essential_repositories(
        roots=[Path(r) for r in args.roots],
        github_owner=args.github_owner,
        include_list=args.include_list,
        db_path=Path(args.db),
        cleanup_log=Path(args.cleanup_log),
        manifest_path=Path(args.manifest),
        dry_run=args.dry_run,
    )
    payload = envelope["payload"]
    print(f"Scanned {payload['scanned_repo_count']} repos; essential={payload['essential_fork_count']}, skipped={payload['skipped_count']} (dry_run={payload['dry_run']})")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()