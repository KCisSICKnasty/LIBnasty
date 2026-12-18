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
    db_path: Path,
    script_lib: Path,
    agents_dir: Path,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    tool_files = [
        {
            "key": "sync_jobs_routing",
            "path": str(script_lib / "sync_jobs_routing.py"),
        },
        {
            "key": "invoke_routed_job",
            "path": str(agents_dir / "tools" / "Invoke-RoutedJob.ps1"),
        },
        {
            "key": "benchmark_jobs_routes",
            "path": str(script_lib / "benchmark_jobs_routes.py"),
        },
        {
            "key": "update_jobs_from_benchmarks",
            "path": str(script_lib / "update_jobs_from_benchmarks.py"),
        },
        {
            "key": "register_jobs_tools",
            "path": str(script_lib / "register_jobs_tools.py"),
        },
        {
            "key": "test_agent_routing_sync",
            "path": str(agents_dir / "tools" / "Test-AgentRoutingSync.ps1"),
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
            "telemetry_db": str(db_path),
            "registered_utc": utc_now,
        }
        existing_tools[tf["key"]] = entry
        updated_count += 1

    tools_data["tools"] = existing_tools
    save_tools_json(tools_json_path, tools_data)

    if tools_json_path.is_file() and bak.is_file():
        append_cleanup_log(cleanup_log, utc_now, tools_json_path, str(bak))

    con = __import__("duckdb").connect(str(db_path))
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
    import os
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    script_lib = get_path("script_library", ".")
    outputs_root = get_path("outputs_root", ".")
    tools_root = get_path("tools_root", ".")
    db_path = get_path("duckdb_path", "suite-index.duckdb")
    agents_dir = Path(os.environ.get("LIBNASTY_AGENTS_DIR", str(script_lib.parent / "Agents")))

    parser = argparse.ArgumentParser(description="Register JOBS routing and benchmark scripts in tools.json.")
    parser.add_argument("--tools-json", default=str(outputs_root / "tools.json"))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--manifest", default=str(script_lib / "tools_registry_jobs_manifest.json"))
    parser.add_argument("--db", default=str(db_path))
    args = parser.parse_args()

    envelope = register_tools(
        tools_json_path=Path(args.tools_json),
        cleanup_log=Path(args.cleanup_log),
        manifest_path=Path(args.manifest),
        db_path=Path(args.db),
        script_lib=script_lib,
        agents_dir=agents_dir,
    )
    payload = envelope["payload"]
    print(f"Registered {payload['tools_registered']} tools -> {args.manifest}")
    print(f"agent_job_routes rows: {payload['agent_job_routes_count']}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")
    for k, v in payload["tool_hashes"].items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()