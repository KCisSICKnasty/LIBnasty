"""Dry-run batch auditor for PALADIN / FCOMiC plugin workspaces.

Default mode is DRY-RUN: it only reads files and appends audit rows to its own
ledger. Pass --apply to run the (currently identical) applied path.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path

_WORKSPACE_ROOT = Path(os.environ.get("LIBNASTY_WORKSPACE_ROOT") or Path.cwd())
AUDIT_COLUMNS = ["Time", "Action", "Path", "KeptCopy", "SHA256", "Result"]
DEFAULT_ROOTS = (_WORKSPACE_ROOT / "paladin", _WORKSPACE_ROOT / "fcomic")
PLUGIN_SUFFIXES = {".esp", ".esl", ".esm"}


def compute_sha256(file_path: Path) -> str:
    if not file_path.is_file():
        return "MISSING"
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def write_audit_row(
    ledger_path: Path,
    action: str,
    target_path: Path,
    kept_copy: str,
    sha256_hex: str,
    result: str,
) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    needs_header = not ledger_path.exists() or ledger_path.stat().st_size == 0
    with ledger_path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if needs_header:
            writer.writerow(AUDIT_COLUMNS)
        timestamp = dt.datetime.now(dt.timezone.utc).isoformat()
        writer.writerow([timestamp, action, str(target_path), kept_copy, sha256_hex, result])


def scan_root(root: Path) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    if not root.is_dir():
        return found
    for plugin in sorted(root.rglob("*")):
        if not plugin.is_file() or plugin.suffix.lower() not in PLUGIN_SUFFIXES:
            continue
        found.append(
            {
                "path": str(plugin),
                "sha256": compute_sha256(plugin),
                "bytes": str(plugin.stat().st_size),
            }
        )
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description="Dry-run batch auditor for PALADIN and FCOMiC plugin workspaces.")
    parser.add_argument("--root", type=Path, action="append", default=None,
                        help="Workspace root to scan (repeatable; defaults to paladin + fcomic)")
    parser.add_argument("--ledger", type=Path, default=_WORKSPACE_ROOT / "audit_ledger.csv")
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--apply", action="store_true", help="Record results as an applied run instead of dry-run.")
    args = parser.parse_args()

    mode = "APPLY" if args.apply else "DRY-RUN"
    roots = args.root if args.root else list(DEFAULT_ROOTS)

    summary: list[dict[str, object]] = []
    for root in roots:
        plugins = scan_root(root)
        status = f"{mode}:{'FOUND' if root.is_dir() else 'ABSENT'}"
        write_audit_row(
            ledger_path=args.ledger,
            action=f"AUDIT_BATCH_{mode}",
            target_path=root,
            kept_copy="",
            sha256_hex=f"{len(plugins)}_PLUGINS" if root.is_dir() else "MISSING",
            result=status,
        )
        summary.append({"root": str(root), "exists": root.is_dir(), "plugin_count": len(plugins), "plugins": plugins})

    payload = {"mode": mode, "ledger": str(args.ledger), "roots": summary}
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
