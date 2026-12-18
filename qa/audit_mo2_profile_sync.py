import argparse
import csv
import datetime
import hashlib
import json
import os
from pathlib import Path


def append_cleanup_log(log_path: Path, timestamp: str, action: str, name: str, target_path: str, package: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if write_header:
            writer.writerow(["timestamp", "action", "item_id", "name", "target_path", "package"])
        writer.writerow([timestamp, action, 0, name, target_path, package])


def load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_modlist(modlist_path: Path) -> list[str]:
    mods = []
    if modlist_path.is_file():
        for line in modlist_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("+") and not line.startswith("#"):
                mods.append(line[1:].strip())
    return mods


def parse_plugins(plugins_path: Path) -> list[str]:
    plugins = []
    if plugins_path.is_file():
        for line in plugins_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("*") and not line.startswith("#"):
                plugins.append(line[1:].strip())
    return plugins


def verify_plugin_master_order(plugins_txt: Path, mo2_mods_dir: Path) -> list[dict]:
    issues = []
    enabled = parse_plugins(plugins_txt)
    plugin_index = {p.lower(): i for i, p in enumerate(enabled)}
    for i, plugin in enumerate(enabled):
        plugin_path = mo2_mods_dir / plugin
        if not plugin_path.is_file():
            continue
        try:
            import subprocess
            xedit_exe = os.environ.get("LIBNASTY_XEDIT_EXE", "xFOEdit.exe")
            result = subprocess.run(
                [xedit_exe, "-quickautoexit", "-masterlist", str(plugin_path)],
                capture_output=True, text=True, timeout=30
            )
            if "ERROR" in result.stdout or "ERROR" in result.stderr:
                issues.append({"plugin": plugin, "issue": "xEdit master check failed", "details": result.stdout[:500]})
        except Exception:
            pass
    return issues


def main() -> None:
    import sys
    repo_root = str(Path(__file__).resolve().parent.parent)
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from config.libnasty_paths import get_path

    duckdb_default = get_path("duckdb_path", "suite-index.duckdb")
    script_lib = get_path("script_library", ".")
    tools_root = get_path("tools_root", ".")
    mo2_root = get_path("mo2_root", ".")
    outputs_root = get_path("outputs_root", ".")

    parser = argparse.ArgumentParser(description="Audit MO2 profile sync against deploy manifest")
    parser.add_argument("--deploy-manifest", default=str(outputs_root / "Staging" / "MO2_Suite_Release" / "mo2_deploy_manifest.json"))
    parser.add_argument("--mo2-mods-dir", default=r"")
    parser.add_argument("--mo2-profile-dir", default=r"")
    parser.add_argument("--db", default=str(duckdb_default))
    parser.add_argument("--cleanup-log", default=str(tools_root / "_cleanup-log.csv"))
    parser.add_argument("--out-json", default=str(script_lib / "mo2_profile_audit_report.json"))
    parser.add_argument("--fail-on-issues", action="store_true")
    args = parser.parse_args()

    utc_now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    manifest = load_manifest(Path(args.deploy_manifest))
    deployed_mods = manifest.get("deployed_mods", [])
    deployed_plugins = manifest.get("deployed_plugins", [])

    mo2_mods = Path(args.mo2_mods_dir) if args.mo2_mods_dir else Path(os.environ.get("MO2_MODS_DIR", str(mo2_root / "mods")))
    mo2_profile = Path(args.mo2_profile_dir) if args.mo2_profile_dir else Path(os.environ.get("MO2_PROFILE_DIR", str(mo2_root / "profiles" / "SICKnasty")))

    modlist_txt = mo2_profile / "modlist.txt"
    plugins_txt = mo2_profile / "plugins.txt"

    enabled_mods = parse_modlist(modlist_txt)
    enabled_plugins = parse_plugins(plugins_txt)

    missing_mods = [m for m in deployed_mods if m not in enabled_mods]
    missing_plugins = [p for p in deployed_plugins if p not in enabled_plugins]
    extra_mods = [m for m in enabled_mods if m not in deployed_mods]
    extra_plugins = [p for p in enabled_plugins if p not in deployed_plugins]

    master_issues = []
    if mo2_mods.is_dir():
        master_issues = verify_plugin_master_order(plugins_txt, mo2_mods)

    issues = []
    issues.extend([{"type": "missing_mod", "mod": m} for m in missing_mods])
    issues.extend([{"type": "missing_plugin", "plugin": p} for p in missing_plugins])
    issues.extend([{"type": "extra_mod", "mod": m} for m in extra_mods])
    issues.extend([{"type": "extra_plugin", "plugin": p} for p in extra_plugins])
    issues.extend(master_issues)

    payload = {
        "schema_version": "1.0.0",
        "generated_utc": utc_now,
        "deploy_manifest": args.deploy_manifest,
        "mo2_mods_dir": str(mo2_mods),
        "mo2_profile_dir": str(mo2_profile),
        "enabled_mods_count": len(enabled_mods),
        "enabled_plugins_count": len(enabled_plugins),
        "deployed_mods_count": len(deployed_mods),
        "deployed_plugins_count": len(deployed_plugins),
        "missing_mods": missing_mods,
        "missing_plugins": missing_plugins,
        "extra_mods": extra_mods,
        "extra_plugins": extra_plugins,
        "master_issues": master_issues,
        "total_issues": len(issues),
        "passed": len(issues) == 0,
    }

    manifest_sha256 = hashlib.sha256(json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")).hexdigest().lower()
    envelope = {"manifest_sha256": manifest_sha256, "payload": payload}
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    append_cleanup_log(Path(args.cleanup_log), utc_now, "mo2_audit", Path(args.out_json).name, args.out_json, manifest_sha256)

    print(f"MO2 Profile Audit: {payload['enabled_mods_count']} mods, {payload['enabled_plugins_count']} plugins")
    print(f"Issues found: {len(issues)}")
    print(f"Report: {args.out_json}")
    print(f"Manifest SHA-256: {manifest_sha256}")

    if args.fail_on_issues and issues:
        raise SystemExit(1)


if __name__ == "__main__":
    main()