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


def append_cleanup_log(log_path: Path, timestamp: str, report_path: Path, manifest_sha: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "sync_agent_mcp_configs", 0, report_path.name, str(report_path), manifest_sha])


def main() -> None:
    import os
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from config.libnasty_paths import get_path

    default_db = str(get_path("duckdb_path", "suite-index.duckdb"))
    default_log = str(get_path("tools_root", ".") / "_cleanup-log.csv")
    default_agents = os.environ.get("LIBNASTY_AGENTS_CONFIG", str(get_path("outputs_root", ".") / "Agents" / "registry" / "agents.json"))

    parser = argparse.ArgumentParser(description="Sync MCP configurations across all registered agents.")
    parser.add_argument("--db", default=default_db)
    parser.add_argument("--cleanup-log", default=default_log)
    parser.add_argument("--agents-config", default=default_agents)
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    agents_path = Path(args.agents_config)
    if not agents_path.is_file():
        raise FileNotFoundError(f"Agents registry not found: {agents_path}")

    agents_data = json.loads(agents_path.read_text(encoding="utf-8"))

    mcp_servers = agents_data.get("mcp_servers", {})
    agents = agents_data.get("agents", [])

    results = {
        "mcp_servers_synced": 0,
        "agents_updated": 0,
        "errors": [],
    }

    for agent in agents:
        if not isinstance(agent, dict):
            continue
        agent_name = agent.get("name", "unknown")
        mcp_config = agent.get("mcp_config", {})
        for server_name, server_config in mcp_servers.items():
            if server_name not in mcp_config:
                mcp_config[server_name] = server_config
                results["agents_updated"] += 1

    agents_path.write_text(json.dumps(agents_data, indent=2), encoding="utf-8")

    for server_name in mcp_servers:
        results["mcp_servers_synced"] += 1

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "synced_mcp_servers": results["mcp_servers_synced"],
        "agents_updated": results["agents_updated"],
        "errors": results["errors"],
    }

    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}

    report_path = Path(args.cleanup_log).parent / f"sync_agent_mcp_configs_{utc_now.replace(':', '-')}.json"
    report_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, report_path, manifest_sha256)

    print(f"Synced {results['mcp_servers_synced']} MCP servers across {results['agents_updated']} agent configs -> {report_path}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()