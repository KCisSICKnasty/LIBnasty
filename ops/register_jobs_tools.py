import argparse
import csv
import datetime
import hashlib
import json
import shutil
from pathlib import Path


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
        writer.writerow([timestamp, "tools_registry_update", 0, target_path.name, str(target_path), backup_path])


def load_tools_json(tools_json_path: Path) -> dict:
    if tools_json_path.is_file():
        data = json.loads(tools_json_path.read_text(encoding="utf-8"))
        if isinstance(data.get("tools"), dict):
            return {"tools": data["tools"]}
        if isinstance(data.get("tools"), list):
            return {"tools": data["tools"]}
    return {"tools": {}}


def save_tools_json(tools_json_path: Path, data: dict) -> None:
    tools_json_path.parent.mkdir(parents=True, exist_ok=True)
    out = dict(data)
    out["tools"] = data.get("tools", {})
    tools_json_path.write_text(json.dumps(out, indent=2), encoding="utf-8")


def register_tools(
    tools_json_path: Path,
    cleanup_log: Path,
    manifest_path: Path,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    tool_files = [
        {
            "key": "sync_jobs_routing",
            "path": r"F:\Claude\Script Library\sync_jobs_routing.py",
        },
        {
            "key": "invoke_routed_job",
            "path": r"F:\Claude\Agents\tools\Invoke-RoutedJob.ps1",
        },
        {
            "key": "benchmark_jobs_routes",
            "path": r"F:\Claude\Script Library\benchmark_jobs_routes.py",
        },
        {
            "key": "update_jobs_from_benchmarks",
            "path": r"F:\Claude\Script Library\update_jobs_from_benchmarks.py",
        },
        {
            "key": "register_jobs_tools",
            "path": r"F:\Claude\Script Library\register_jobs_tools.py",
        },
        {
            "key": "test_agent_routing_sync",
            "path": r"F:\Claude\Agents\tools\Test-AgentRoutingSync.ps1",
        },
    ]

    tools_data = load_tools_json(tools_json_path)
    existing_tools = tools_data.get("tools", {})

    bak = tools_json_path.with_suffix(tools_json_path.suffix + ".bak")
    if tools_json_path.is_file():
        shutil.copy2(tools_json_path, bak)

    updated_count = 0
    hashes = {}

    for tf in tool_files:
        p = Path(tf["path"])
        if not p.is_file():
            print(f"Warning: {p} not found, skipping")
            continue
        sha = compute_sha256(p)
        hashes[tf["key"]] = sha

        entry = {
            "key": tf["key"],
            "category": "multi-agent-job-routing",
            "path": str(p),
            "sha256": sha,
            "telemetry_db": r"D:\Claude\suite-index.duckdb",
            "registered_utc": utc_now,
        }
        existing_tools[tf["key"]] = entry
        updated_count += 1

    tools_data["tools"] = existing_tools
    save_tools_json(tools_json_path, tools_data)

    if tools_json_path.is_file() and bak.is_file():
        append_cleanup_log(cleanup_log, utc_now, tools_json_path, str(bak))

    con = __import__("duckdb").connect(r"D:\Claude\suite-index.duckdb")
    row_count = con.execute("SELECT COUNT(*) FROM agent_job_routes").fetchone()[0]
    con.close()

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "tools_registered": updated_count,
        "tool_hashes": hashes,
        "agent_job_routes_count": int(row_count),
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return envelope


def main() -> None:
    parser = argparse.ArgumentParser(description="Register JOBS routing and benchmark scripts in tools.json.")
    parser.add_argument("--tools-json", default=r"D:\Claude\tools.json")
    parser.add_argument("--cleanup-log", default=r"F:\Claude\Tools\_cleanup-log.csv")
    parser.add_argument("--manifest", default=r"F:\Claude\Script Library\tools_registry_jobs_manifest.json")
    args = parser.parse_args()

    envelope = register_tools(
        tools_json_path=Path(args.tools_json),
        cleanup_log=Path(args.cleanup_log),
        manifest_path=Path(args.manifest),
    )
    payload = envelope["payload"]
    print(f"Registered {payload['tools_registered']} tools -> {args.manifest}")
    print(f"agent_job_routes rows: {payload['agent_job_routes_count']}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")
    for k, v in payload["tool_hashes"].items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()