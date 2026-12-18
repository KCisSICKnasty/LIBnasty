import argparse
import csv
import datetime
import hashlib
import json
import subprocess
from pathlib import Path


ROUTING_MAP = {
    "flux2-klein": "diffusion_models",
    "flux1-dev": "diffusion_models",
    "qwen-image": "diffusion_models",
    "z-image-turbo": "diffusion_models",
    "hidream-i1": "diffusion_models",
    "lumina-image-2": "diffusion_models",
    "auraflow": "diffusion_models",
    "pixart-sigma": "diffusion_models",
    "sdxl": "checkpoints",
    "kolors": "checkpoints",
    "controlnet-union": "controlnet",
    "ic-light": "unet",
    "marigold": "diffusion_models",
    "stablematerial": "diffusion_models",
    "hunyuan3d": "checkpoints",
    "trellis": "checkpoints",
    "triposr": "checkpoints",
    "sf3d": "checkpoints",
    "instantmesh": "checkpoints",
    "spar3d": "checkpoints",
    "craftsman3d": "checkpoints",
    "triposg": "checkpoints",
    "partcrafter": "checkpoints",
    "meshanything": "checkpoints",
    "unique3d": "checkpoints",
    "wonder3d": "checkpoints",
    "era3d": "checkpoints",
    "unirig": "checkpoints",
    "rignet": "checkpoints",
    "stable-audio": "audio_encoders",
    "ace-step": "checkpoints",
}


def append_cleanup_log(log_path: Path, timestamp: str, item_id: int, name: str, junction_path: Path, target_dir: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "mklink_junction", item_id, name, str(junction_path), str(target_dir)])


def create_junction(link_path: Path, target_path: Path) -> tuple[bool, str]:
    if link_path.exists() or link_path.is_symlink():
        return False, "already_exists"
    link_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0:
        return True, "created"
    return False, (proc.stderr.strip() or proc.stdout.strip() or f"exit_{proc.returncode}")


def route_verified_weights(
    manifest_path: Path,
    comfy_models_dir: Path,
    routing_manifest_path: Path,
    cleanup_log_path: Path,
    dry_run: bool,
) -> dict:
    raw = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    payload = raw.get("payload", raw)
    repositories = payload.get("repositories", [])
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    records = []

    for repo in repositories:
        status = repo.get("status", "")
        if status != "verified":
            continue
        weights_dir = Path(repo["weights_dir"])
        if not weights_dir.is_dir():
            continue

        folder_key = weights_dir.parent.name.lower()
        subdir = ROUTING_MAP.get(folder_key)
        if not subdir:
            continue

        item_id = int(repo.get("item_id", 0))
        name = repo.get("name", folder_key)
        repo_id = repo.get("repo_id", folder_key)
        junction_path = comfy_models_dir / subdir / weights_dir.parent.name

        if dry_run:
            action_status = "dry_run_ready"
        else:
            created, detail = create_junction(junction_path, weights_dir)
            action_status = detail
            if created:
                append_cleanup_log(cleanup_log_path, utc_now, item_id, name, junction_path, weights_dir)

        digest = hashlib.sha256(f"{item_id}|{repo_id}|{weights_dir}|{junction_path}|{action_status}".encode("utf-8")).hexdigest().lower()
        records.append(
            {
                "item_id": item_id,
                "name": name,
                "repo_id": repo_id,
                "comfy_subdir": subdir,
                "junction_path": str(junction_path),
                "source_weights_dir": str(weights_dir),
                "status": action_status,
                "sha256": digest,
            }
        )

    out_payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "mode": "dry_run" if dry_run else "junction_routing",
        "source_manifest": str(manifest_path),
        "comfy_models_dir": str(comfy_models_dir),
        "routed_count": len(records),
        "junctions": records,
    }
    manifest_sha256 = hashlib.sha256(json.dumps(out_payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {
        "manifest_sha256": manifest_sha256,
        "payload": out_payload,
    }
    routing_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    routing_manifest_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return envelope


def main() -> None:
    import sys
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)
    from config.libnasty_paths import get_path
    script_lib = get_path("script_library")
    tools_root = get_path("tools_root")
    parser = argparse.ArgumentParser(description="Route verified weights into ComfyUI models/ via directory junctions.")
    parser.add_argument("--manifest", default=str(script_lib / "hf_weights_manifest.json"))
    parser.add_argument("--comfy-models", default=str(tools_root / "ComfyUI" / "models"))
    parser.add_argument("--out-manifest", default=str(script_lib / "comfy_junction_manifest.json"))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    envelope = route_verified_weights(
        manifest_path=Path(args.manifest),
        comfy_models_dir=Path(args.comfy_models),
        routing_manifest_path=Path(args.out_manifest),
        cleanup_log_path=Path(args.cleanup_log),
        dry_run=args.dry_run,
    )
    payload = envelope["payload"]
    print(f"Processed {payload['routed_count']} verified weight directories -> {args.out_manifest}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()