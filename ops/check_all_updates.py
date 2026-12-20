import argparse
import concurrent.futures
import datetime
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

GITHUB_INDEX_DEFAULT = Path(r"F:\Claude\Script Library\github_index.json")
PATCH_MY_PC_DEFAULT = Path(r"F:\Claude\Resource Library\mossy_tool_manifest.json")
WATCH_MODS_DEFAULT = Path(r"F:\Claude\Script Library\update_watch_mods.json")
OUTPUT_DIR_DEFAULT = Path(r"F:\Claude\Resource Library\update_checks")
USER_AGENT = "KC-UpdateChecker/1.0"


def read_json_no_fail(path):
    raw = path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    return json.loads(text), has_bom


def get_local_head(local_path):
    if not local_path or not Path(local_path).exists():
        return ""
    try:
        proc = subprocess.run(
            ["git", "-C", str(local_path), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except Exception:
        return ""
    return ""


def get_remote_head(upstream_url, timeout_sec):
    try:
        proc = subprocess.run(
            ["git", "ls-remote", upstream_url, "HEAD"],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip().split()[0], ""
        err = (proc.stderr or "").strip().splitlines()
        return "", err[0][:160] if err else f"exit_{proc.returncode}"
    except subprocess.TimeoutExpired:
        return "", "timeout"
    except Exception as exc:
        return "", str(exc)[:160]


def check_one_repo(entry, offline, timeout_sec):
    slug = entry.get("slug", "")
    local_path = entry.get("local_path", "")
    upstream_url = entry.get("upstream_url", "")
    fork_status = entry.get("fork_status", "")
    recorded_sha = entry.get("head_commit_sha", "") or ""
    local_sha = recorded_sha
    if local_path and Path(local_path).exists():
        live_sha = get_local_head(local_path)
        if live_sha:
            local_sha = live_sha
        exists = True
    else:
        exists = False
    if not upstream_url:
        return {
            "slug": slug,
            "fork_status": fork_status,
            "local_exists": exists,
            "local_sha": local_sha,
            "upstream_sha": "",
            "status": "no_upstream",
            "error": "",
        }
    if offline:
        return {
            "slug": slug,
            "fork_status": fork_status,
            "local_exists": exists,
            "local_sha": local_sha,
            "upstream_sha": "",
            "status": "missing_dir" if not exists else "skipped_offline",
            "error": "",
        }
    remote_sha, err = get_remote_head(upstream_url, timeout_sec)
    if err:
        return {
            "slug": slug,
            "fork_status": fork_status,
            "local_exists": exists,
            "local_sha": local_sha,
            "upstream_sha": "",
            "status": "check_error",
            "error": err,
        }
    if not exists:
        status = "missing_dir"
    elif local_sha and remote_sha == local_sha:
        status = "up_to_date"
    elif local_sha and remote_sha != local_sha:
        status = "upstream_ahead"
    else:
        status = "unknown_local_sha"
    return {
        "slug": slug,
        "fork_status": fork_status,
        "local_exists": exists,
        "local_sha": local_sha,
        "upstream_sha": remote_sha,
        "status": status,
        "error": "",
    }


def check_patch_my_pc(path):
    if not path.exists():
        return {
            "path": str(path),
            "status": "missing_manifest",
            "has_bom": False,
            "total_entries": 0,
            "updated_count": 0,
            "last_scan_utc": "",
            "age_days": None,
        }
    try:
        data, has_bom = read_json_no_fail(path)
    except Exception as exc:
        return {
            "path": str(path),
            "status": "parse_error",
            "has_bom": False,
            "total_entries": 0,
            "updated_count": 0,
            "last_scan_utc": "",
            "age_days": None,
            "error": str(exc)[:160],
        }
    total_entries = int(data.get("totalEntries", 0) or 0)
    updated_count = int(data.get("updatedCount", 0) or 0)
    last_scan_utc = str(data.get("lastScanUtc", "") or "")
    age_days = None
    if last_scan_utc:
        try:
            iso = last_scan_utc.replace("Z", "+00:00")
            dt = datetime.datetime.fromisoformat(iso)
            now = datetime.datetime.now(datetime.timezone.utc)
            age_days = round((now - dt).total_seconds() / 86400.0, 2)
        except Exception:
            age_days = None
    if total_entries == 0:
        status = "empty_manifest"
    elif age_days is not None and age_days > 7.0:
        status = "stale_scan"
    else:
        status = "ok"
    return {
        "path": str(path),
        "status": status,
        "has_bom": has_bom,
        "total_entries": total_entries,
        "updated_count": updated_count,
        "last_scan_utc": last_scan_utc,
        "age_days": age_days,
    }


def check_nexus_mod(mod, api_key, offline, skip_nexus, timeout_sec):
    mod_id = mod.get("nexus_id")
    name = mod.get("name", f"mod_{mod_id}")
    role = mod.get("role", "tracked")
    local_version = str(mod.get("local_version", "") or "")
    if offline:
        return {
            "nexus_id": mod_id,
            "name": name,
            "role": role,
            "local_version": local_version,
            "latest_version": "",
            "updated_utc": "",
            "status": "skipped_offline",
            "error": "",
        }
    if skip_nexus or not api_key:
        return {
            "nexus_id": mod_id,
            "name": name,
            "role": role,
            "local_version": local_version,
            "latest_version": "",
            "updated_utc": "",
            "status": "skipped_no_api_key",
            "error": "",
        }
    url = f"https://api.nexusmods.com/v1/games/fallout4/mods/{mod_id}.json"
    req = urllib.request.Request(
        url,
        headers={"apikey": api_key, "User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        latest_version = str(payload.get("version", "") or "")
        ts = payload.get("updated_timestamp")
        updated_utc = ""
        if ts:
            updated_utc = datetime.datetime.fromtimestamp(
                int(ts), tz=datetime.timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
        if local_version and latest_version and local_version != latest_version:
            status = "update_available"
        elif local_version and latest_version == local_version:
            status = "up_to_date"
        else:
            status = "checked_no_local_version"
        return {
            "nexus_id": mod_id,
            "name": name,
            "role": role,
            "local_version": local_version,
            "latest_version": latest_version,
            "updated_utc": updated_utc,
            "status": status,
            "error": "",
        }
    except urllib.error.HTTPError as exc:
        return {
            "nexus_id": mod_id,
            "name": name,
            "role": role,
            "local_version": local_version,
            "latest_version": "",
            "updated_utc": "",
            "status": "check_error",
            "error": f"http_{exc.code}",
        }
    except Exception as exc:
        return {
            "nexus_id": mod_id,
            "name": name,
            "role": role,
            "local_version": local_version,
            "latest_version": "",
            "updated_utc": "",
            "status": "check_error",
            "error": str(exc)[:160],
        }


def render_markdown(report):
    lines = []
    lines.append(f"# Update Check Report ({report['generated_date']})")
    lines.append("")
    lines.append(f"Generated: `{report['generated_utc']}` | Mode: `{report['mode']}`")
    lines.append("")
    pmp = report["patch_my_pc"]
    lines.append("## Patch My PC Home Updater")
    lines.append(
        f"- Status: `{pmp['status']}` | Entries: `{pmp['total_entries']}` | "
        f"Updated: `{pmp['updated_count']}` | Last scan: `{pmp['last_scan_utc'] or 'unknown'}` | "
        f"UTF-8 BOM: `{pmp['has_bom']}`"
    )
    lines.append("")
    rs = report["github_summary"]
    lines.append("## GitHub Repos")
    lines.append(
        f"- Checked: `{rs['total']}` | Up to date: `{rs['up_to_date']}` | "
        f"Upstream ahead: `{rs['upstream_ahead']}` | Missing dir: `{rs['missing_dir']}` | "
        f"Errors: `{rs['check_error']}` | Offline/Skipped: `{rs['skipped_offline'] + rs['no_upstream']}`"
    )
    ahead = [r for r in report["github_repos"] if r["status"] == "upstream_ahead"]
    if ahead:
        lines.append("")
        lines.append("### Repos With Upstream Updates")
        lines.append("| Slug | Mode | Local SHA | Upstream SHA |")
        lines.append("| --- | --- | --- | --- |")
        for r in ahead[:100]:
            lines.append(
                f"| `{r['slug']}` | `{r['fork_status']}` | "
                f"`{r['local_sha'][:8]}` | `{r['upstream_sha'][:8]}` |"
            )
    errs = [r for r in report["github_repos"] if r["status"] == "check_error"]
    if errs:
        lines.append("")
        lines.append("### GitHub Check Errors")
        for r in errs[:50]:
            lines.append(f"- `{r['slug']}`: `{r['error']}`")
    lines.append("")
    ns = report["nexus_summary"]
    lines.append("## Nexus Tracked Mods")
    lines.append(
        f"- Tracked: `{ns['total']}` | Update available: `{ns['update_available']}` | "
        f"Up to date: `{ns['up_to_date']}` | No local version: `{ns['checked_no_local_version']}` | "
        f"Skipped (no API key/offline): `{ns['skipped_no_api_key'] + ns['skipped_offline']}` | "
        f"Errors: `{ns['check_error']}`"
    )
    if report["nexus_mods"]:
        lines.append("")
        lines.append("| ID | Name | Role | Local | Latest | Status |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for m in report["nexus_mods"]:
            lines.append(
                f"| `{m['nexus_id']}` | {m['name']} | `{m['role']}` | "
                f"`{m['local_version'] or '-'}` | `{m['latest_version'] or '-'}` | `{m['status']}` |"
            )
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--github-index", type=Path, default=GITHUB_INDEX_DEFAULT)
    parser.add_argument("--patch-my-pc", type=Path, default=PATCH_MY_PC_DEFAULT)
    parser.add_argument("--watch-mods", type=Path, default=WATCH_MODS_DEFAULT)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR_DEFAULT)
    parser.add_argument("--only-forked", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-nexus", action="store_true")
    args = parser.parse_args()

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    gen_date = now_utc.strftime("%Y-%m-%d")
    gen_utc = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    gh_data, _ = read_json_no_fail(args.github_index)
    entries = [e for e in gh_data.get("entries", []) if isinstance(e, dict)]
    if args.only_forked:
        entries = [e for e in entries if e.get("fork_status") == "forked_and_reanchored"]
    if args.limit and args.limit > 0:
        entries = entries[: args.limit]

    repo_results = []
    if args.offline or len(entries) <= 1:
        for e in entries:
            repo_results.append(check_one_repo(e, args.offline, args.timeout))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = [pool.submit(check_one_repo, e, False, args.timeout) for e in entries]
            for fut in concurrent.futures.as_completed(futs):
                repo_results.append(fut.result())
    repo_results.sort(key=lambda r: (r["status"] != "upstream_ahead", r["slug"].lower()))

    gh_counts = {
        "total": len(repo_results),
        "up_to_date": 0,
        "upstream_ahead": 0,
        "missing_dir": 0,
        "no_upstream": 0,
        "skipped_offline": 0,
        "unknown_local_sha": 0,
        "check_error": 0,
    }
    for r in repo_results:
        k = r["status"]
        gh_counts[k] = gh_counts.get(k, 0) + 1

    pmp_result = check_patch_my_pc(args.patch_my_pc)

    watch_mods = []
    if args.watch_mods.exists():
        wdata, _ = read_json_no_fail(args.watch_mods)
        watch_mods = [m for m in wdata.get("mods", []) if isinstance(m, dict)]

    api_key = os.environ.get("NEXUS_API_KEY", "").strip()
    nexus_results = [
        check_nexus_mod(m, api_key, args.offline, args.skip_nexus, args.timeout)
        for m in watch_mods
    ]
    nx_counts = {
        "total": len(nexus_results),
        "update_available": 0,
        "up_to_date": 0,
        "checked_no_local_version": 0,
        "skipped_no_api_key": 0,
        "skipped_offline": 0,
        "check_error": 0,
    }
    for m in nexus_results:
        k = m["status"]
        nx_counts[k] = nx_counts.get(k, 0) + 1

    report = {
        "schema_version": "1.0",
        "generated_date": gen_date,
        "generated_utc": gen_utc,
        "mode": "offline" if args.offline else ("only_forked" if args.only_forked else "full"),
        "patch_my_pc": pmp_result,
        "github_summary": gh_counts,
        "nexus_summary": nx_counts,
        "github_repos": repo_results,
        "nexus_mods": nexus_results,
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    dated_json = args.output_dir / f"update_report_{gen_date}.json"
    dated_md = args.output_dir / f"update_report_{gen_date}.md"
    latest_json = args.output_dir / "latest_update_report.json"
    latest_md = args.output_dir / "latest_update_report.md"
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    stamped_json = args.output_dir / f"update_report_{stamp}.json"
    stamped_md = args.output_dir / f"update_report_{stamp}.md"

    json_text = json.dumps(report, indent=2) + "\n"
    md_text = render_markdown(report)

    for target, body in [
        (stamped_json, json_text),
        (stamped_md, md_text),
        (dated_json, json_text),
        (latest_json, json_text),
        (dated_md, md_text),
        (latest_md, md_text),
    ]:
        target.write_text(body, encoding="utf-8", newline="\n")

    print(
        json.dumps(
            {
                "report_md": str(latest_md),
                "report_json": str(latest_json),
                "patch_my_pc": pmp_result["status"],
                "github_summary": gh_counts,
                "nexus_summary": nx_counts,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
