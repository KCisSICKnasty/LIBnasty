import argparse
import csv
import datetime
import hashlib
import json
import os
from pathlib import Path
from huggingface_hub import HfApi, snapshot_download


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def append_cleanup_log(log_path: Path, timestamp: str, item_id: int, name: str, local_dir: Path, repo_id: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, "hf_snapshot_download", item_id, name, str(local_dir), repo_id])


def verify_and_download(
    script_lib_dir: Path,
    manifest_path: Path,
    cleanup_log_path: Path,
    revision: str,
    token: str | None,
    dry_run: bool,
) -> dict:
    api = HfApi(token=token)
    descriptors = sorted(script_lib_dir.rglob("hf_repo.json"))
    results = []
    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    for descriptor_path in descriptors:
        raw_data = json.loads(descriptor_path.read_text(encoding="utf-8-sig"))
        repo_id = raw_data["repo_id"]
        item_id = int(raw_data.get("item_id", 0))
        name = raw_data.get("name", repo_id)
        weights_dir = descriptor_path.parent / "weights"

        remote_hashes = {}
        try:
            repo_info = api.repo_info(repo_id=repo_id, repo_type="model", revision=revision, files_metadata=True)
            for sibling in repo_info.siblings or []:
                if sibling.lfs and sibling.lfs.sha256:
                    remote_hashes[sibling.rfilename] = sibling.lfs.sha256.lower()
        except Exception as exc:
            results.append(
                {
                    "item_id": item_id,
                    "name": name,
                    "repo_id": repo_id,
                    "descriptor_path": str(descriptor_path),
                    "weights_dir": str(weights_dir),
                    "status": f"metadata_error: {exc}",
                    "files": [],
                }
            )
            continue

        if dry_run:
            results.append(
                {
                    "item_id": item_id,
                    "name": name,
                    "repo_id": repo_id,
                    "descriptor_path": str(descriptor_path),
                    "weights_dir": str(weights_dir),
                    "status": "dry_run_ready",
                    "expected_lfs_count": len(remote_hashes),
                    "files": [],
                }
            )
            continue

        try:
            weights_dir.mkdir(parents=True, exist_ok=True)
            snapshot_download(
                repo_id=repo_id,
                repo_type="model",
                revision=revision,
                local_dir=str(weights_dir),
                token=token,
            )
            append_cleanup_log(cleanup_log_path, utc_now, item_id, name, weights_dir, repo_id)
        except Exception as exc:
            results.append(
                {
                    "item_id": item_id,
                    "name": name,
                    "repo_id": repo_id,
                    "descriptor_path": str(descriptor_path),
                    "weights_dir": str(weights_dir),
                    "status": f"download_error: {exc}",
                    "files": [],
                }
            )
            continue

        file_records = []
        mismatches = 0
        for file_path in sorted(p for p in weights_dir.rglob("*") if p.is_file()):
            rel_path = file_path.relative_to(weights_dir).as_posix()
            if rel_path.startswith(".cache/"):
                continue
            local_sha256 = compute_sha256(file_path)
            expected_sha256 = remote_hashes.get(rel_path)
            if expected_sha256 is None:
                verification = "untracked_non_lfs"
            elif local_sha256 == expected_sha256:
                verification = "verified_match"
            else:
                verification = "sha256_mismatch"
                mismatches += 1
            file_records.append(
                {
                    "relative_path": rel_path,
                    "size_bytes": file_path.stat().st_size,
                    "sha256": local_sha256,
                    "expected_lfs_sha256": expected_sha256,
                    "verification": verification,
                }
            )

        status = "verified" if mismatches == 0 else f"checksum_mismatch ({mismatches})"
        results.append(
            {
                "item_id": item_id,
                "name": name,
                "repo_id": repo_id,
                "descriptor_path": str(descriptor_path),
                "weights_dir": str(weights_dir),
                "status": status,
                "file_count": len(file_records),
                "files": file_records,
            }
        )

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "script_lib_dir": str(script_lib_dir),
        "mode": "dry_run" if dry_run else "download_and_verify",
        "total_descriptors": len(descriptors),
        "repositories": results,
    }
    payload_bytes = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
    manifest_sha256 = hashlib.sha256(payload_bytes).hexdigest().lower()
    envelope = {
        "manifest_sha256": manifest_sha256,
        "payload": payload,
    }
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
    parser = argparse.ArgumentParser(description="Download and SHA-256 verify staged Hugging Face repositories.")
    parser.add_argument("--script-lib", default=str(script_lib))
    parser.add_argument("--manifest", default=str(script_lib / "hf_weights_manifest.json"))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--revision", default="main")
    parser.add_argument("--token", default=os.environ.get("HF_TOKEN"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    envelope = verify_and_download(
        script_lib_dir=Path(args.script_lib),
        manifest_path=Path(args.manifest),
        cleanup_log_path=Path(args.cleanup_log),
        revision=args.revision,
        token=args.token,
        dry_run=args.dry_run,
    )
    payload = envelope["payload"]
    print(f"Processed {payload['total_descriptors']} descriptors -> {args.manifest}")
    print(f"Manifest SHA-256: {envelope['manifest_sha256']}")


if __name__ == "__main__":
    main()