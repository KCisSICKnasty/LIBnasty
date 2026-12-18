import argparse
import csv
import datetime
import hashlib
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path
import duckdb

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path


def append_cleanup_log(log_path: Path, timestamp: str, action: str, name: str, target_path: str, package: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, action, 0, name, target_path, package])


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def extract_zip(zip_path: Path, dest_dir: Path) -> list[Path]:
    extracted = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(dest_dir)
        for member in zf.namelist():
            p = dest_dir / member
            if p.is_file():
                extracted.append(p)
    return extracted


def find_plugins_in_dir(root: Path) -> list[Path]:
    plugins = []
    for ext in ("*.esp", "*.esl", "*.esm"):
        plugins.extend(root.rglob(ext))
    return [p for p in plugins if p.is_file()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy built mods to MO2 staging directory")
    _out = get_path("outputs_root", ".")
    _staging = _out / "Staging" / "MO2_Suite_Release"
    parser.add_argument("--source-root", default=str(_out))
    parser.add_argument("--staging-root", default=str(_staging))
    parser.add_argument("--db", default=str(get_path("duckdb_path", "suite-index.duckdb")))
    parser.add_argument("--cleanup-log", default=str(get_path("tools_root", ".") / "_cleanup-log.csv"))
    parser.add_argument("--out-json", default=str(_staging / "mo2_deploy_manifest.json"))
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    source_root = Path(args.source_root)
    staging_root = Path(args.staging_root)
    staging_root.mkdir(parents=True, exist_ok=True)

    db_path = Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS mo2_deployments (
            mod_name VARCHAR,
            mod_path VARCHAR,
            plugin_name VARCHAR,
            plugin_path VARCHAR,
            plugin_sha256 VARCHAR,
            is_esl BOOLEAN,
            deployed_utc VARCHAR,
            PRIMARY KEY (mod_name, plugin_name, deployed_utc)
        )
        """
    )

    deployed_mods = []
    deployed_plugins = []
    rows = []

    for mod_dir in source_root.iterdir():
        if not mod_dir.is_dir():
            continue
        if mod_dir.name.startswith("_") or mod_dir.name.startswith("."):
            continue

        data_dir = mod_dir / "Data"
        fomod_dir = mod_dir / "FOMOD"
        if not data_dir.is_dir():
            continue

        staging_mod_dir = staging_root / mod_dir.name
        if staging_mod_dir.exists():
            shutil.rmtree(staging_mod_dir)
        shutil.copytree(data_dir, staging_mod_dir / "Data")
        if fomod_dir.is_dir():
            shutil.copytree(fomod_dir, staging_mod_dir / "FOMOD")

        deployed_mods.append(mod_dir.name)

        plugins = find_plugins_in_dir(data_dir)
        for plugin in plugins:
            plugin_sha256 = compute_sha256(plugin)
            is_esl = False
            try:
                with plugin.open("rb") as handle:
                    data = handle.read(512)
                if len(data) >= 28 and data[0:4] == b"TES4":
                    header_flags = int.from_bytes(data[24:28], "little")
                    is_esl = bool(header_flags & 0x200)
            except Exception:
                pass

            deployed_plugins.append(plugin.name)
            rows.append({
                "mod_name": mod_dir.name,
                "mod_path": str(staging_mod_dir),
                "plugin_name": plugin.name,
                "plugin_path": str(staging_mod_dir / "Data" / plugin.relative_to(data_dir)),
                "plugin_sha256": plugin_sha256,
                "is_esl": is_esl,
                "deployed_utc": utc_now,
            })

    for row in rows:
        con.execute(
            "INSERT OR REPLACE INTO mo2_deployments VALUES (?, ?, ?, ?, ?, ?, ?)",
            [row["mod_name"], row["mod_path"], row["plugin_name"], row["plugin_path"], row["plugin_sha256"], row["is_esl"], row["deployed_utc"]]
        )
    con.close()

    manifest = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "source_root": str(source_root),
        "staging_root": str(staging_root),
        "deployed_mods": deployed_mods,
        "deployed_plugins": deployed_plugins,
    }

    manifest_sha256 = hashlib.sha256(json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": manifest}

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")

    append_cleanup_log(Path(args.cleanup_log), utc_now, "mo2_deploy", out_path.name, str(out_path), manifest_sha256)

    print(f"MO2 Deploy: {len(deployed_mods)} mods, {len(deployed_plugins)} plugins")
    print(f"Manifest: {out_path}")
    print(f"Manifest SHA-256: {manifest_sha256}")


if __name__ == "__main__":
    main()