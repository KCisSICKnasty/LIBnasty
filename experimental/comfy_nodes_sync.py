import argparse
import csv
import datetime
import hashlib
import json
import subprocess
from pathlib import Path


COMFY_NODES = [
    {"key": "hunyuan3d-2", "name": "ComfyUI-Hunyuan3DWrapper", "repo": "https://github.com/kijai/ComfyUI-Hunyuan3DWrapper.git"},
    {"key": "trellis-2", "name": "ComfyUI-TRELLIS", "repo": "https://github.com/if-ai/ComfyUI-TRELLIS.git"},
    {"key": "marigold", "name": "ComfyUI-Marigold", "repo": "https://github.com/kijai/ComfyUI-Marigold.git"},
    {"key": "ic-light", "name": "ComfyUI-IC-Light", "repo": "https://github.com/kijai/ComfyUI-IC-Light.git"},
]


def append_cleanup_log(log_path: Path, timestamp: str, name: str, link_path: Path, repo_url: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "comfy_node_sync", 0, name, str(link_path), repo_url])


def create_junction(link_path: Path, target_path: Path) -> tuple[bool, str]:
    if link_path.exists() or link_path.is_symlink():
        return False, "already_linked"
    link_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)], capture_output=True, text=True)
    if proc.returncode == 0:
        return True, "junction_created"
    return False, (proc.stderr.strip() or proc.stdout.strip() or f"exit_{proc.returncode}")


def sync_nodes(
    staging_dir: Path,
    comfy_nodes_dir: Path,
    manifest_path: Path,
    cleanup_log_path: Path,
    install_reqs: bool,
    dry_run: bool,
) -> dict:
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    entries = []

    for node in COMFY_NODES:
        name = node["name"]
        repo_url = node["repo"]
        local_repo = staging_dir / name
        junction_target = comfy_nodes_dir / name

        if dry_run:
            status = "dry_run_ready"
        else:
            staging_dir.mkdir(parents=True, exist_ok=True)
            if not local_repo.exists():
                clone_proc = subprocess.run(
                    ["git", "clone", "--depth", "1", repo_url, str(local_repo)],
                    capture_output=True,
                    text=True,
                )
                if clone_proc.returncode != 0:
                    status = f"clone_error: {clone_proc.stderr.strip()}"
                    entries.append({"name": name, "repo": repo_url, "status": status})
                    continue
            req_file = local_repo / "requirements.txt"
            if install_reqs and req_file.is_file():
                subprocess.run(["py", "-3", "-m", "pip", "install", "-r", str(req_file), "--quiet"], check=False)
            created, link_status = create_junction(junction_target, local_repo)
            status = link_status
            if created:
                append_cleanup_log(cleanup_log_path, utc_now, name, junction_target, repo_url)

        sha256 = hashlib.sha256(f"{name}|{repo_url}|{local_repo}|{junction_target}|{status}".encode("utf-8")).hexdigest().lower()
        entries.append(
            {
                "key": node["key"],
                "name": name,
                "repo": repo_url,
                "staging_path": str(local_repo),
                "comfy_node_path": str(junction_target),
                "status": status,
                "sha256": sha256,
            }
        )

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "mode": "dry_run" if dry_run else "sync_and_link",
        "staging_dir": str(staging_dir),
        "comfy_nodes_dir": str(comfy_nodes_dir),
        "node_count": len(entries),
        "nodes": entries,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return envelope


def main() -> None:
    import sys
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)
    from config.libnasty_paths import get_path
    script_lib = get_path("script_library")
    tools_root = get_path("tools_root")
    parser = argparse.ArgumentParser(description="Clone and link ComfyUI custom_nodes via directory junctions.")
    parser.add_argument("--staging-dir", default=str(script_lib / "comfy_nodes"))
    parser.add_argument("--comfy-nodes", default=str(tools_root / "ComfyUI" / "custom_nodes"))
    parser.add_argument("--manifest", default=str(script_lib / "comfy_nodes_manifest.json"))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--install-reqs", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    envelope = sync_nodes(
        staging_dir=Path(args.staging_dir),
        comfy_nodes_dir=Path(args.comfy_nodes),
        manifest_path=Path(args.manifest),
        cleanup_log_path=Path(args.cleanup_log),
        install_reqs=args.install_reqs,
        dry_run=args.dry_run,
    )
    print(f"Synced {envelope['payload']['node_count']} nodes -> {args.manifest}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()