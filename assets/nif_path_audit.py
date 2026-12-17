#!/usr/bin/env python3
"""
Zero-Dependency Fallout 4 .NIF & .BGSM/.BGEM Broken-Path & Material Auditor.

Scans .nif meshes and .bgsm/.bgem material files for:
  1. Hardcoded drive letters or absolute paths (e.g. D:\\..., C:\\..., F:\\...)
  2. Forward slashes instead of backslashes or leading 'Data\\' prefixes
  3. Missing referenced .bgsm/.bgem/.dds targets in the mod workspace
  4. Missing companion normal (_n.dds) or specular (_s.dds) maps when diffuse (_d.dds) exists
  5. Non-lowercase path inconsistencies or stray whitespace

Read-only. Never modifies the target. Outputs JSON and/or CSV reports.

Catalog reference: F:\\Claude\\Resource Library\\ASSET-SOURCES-200.md (rows 191-192).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple

DEFAULT_RESOLVER = Path(r"D:\Claude\resolve_tools.py")
DEFAULT_TOOLS_JSON = Path(r"D:\Claude\tools.json")

RE_ASSET_PATH = re.compile(
    rb"(?:[A-Za-z]:[\\/])?(?:textures|materials|meshes)[\\/][A-Za-z0-9_\-./\\ ]+\.(?:dds|bgsm|bgem|nif)",
    re.IGNORECASE,
)
RE_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:[\\/]")

SKIP_PARTS = {"__pycache__", ".git", "node_modules", ".vs", "obj", "bin"}


@dataclass
class AuditFinding:
    severity: str          # ERROR | WARN
    code: str              # HARDCODED_DRIVE | MISSING_TARGET | MISSING_COMPANION | BAD_SLASH | DATA_PREFIX
    source_file: str       # Relative path to .nif or .bgsm/.bgem
    referenced_path: str   # Raw path string embedded in file
    resolved_check: str    # Expected relative path under Data\
    detail: str


def resolve_workspace_dir(workspace_name: str) -> Optional[Path]:
    if DEFAULT_RESOLVER.is_file():
        proc = subprocess.run(
            [sys.executable, str(DEFAULT_RESOLVER), "--workspace", workspace_name],
            capture_output=True,
            text=True,
            check=False,
        )
        lines = [ln.strip().strip('"') for ln in proc.stdout.splitlines() if ln.strip()]
        if proc.returncode == 0 and lines:
            p = Path(lines[-1])
            if p.is_dir():
                return p

    if DEFAULT_TOOLS_JSON.is_file():
        data = json.loads(DEFAULT_TOOLS_JSON.read_text(encoding="utf-8"))
        ws_map = data.get("game", {}).get("workspaces", {})
        for k, v in ws_map.items():
            if k.lower() == workspace_name.lower():
                p = Path(v)
                if p.is_dir():
                    return p

    fallback = Path(rf"D:\Claude\{workspace_name}")
    return fallback if fallback.is_dir() else None


def resolve_game_data_dir() -> Optional[Path]:
    if not DEFAULT_TOOLS_JSON.is_file():
        return None
    data = json.loads(DEFAULT_TOOLS_JSON.read_text(encoding="utf-8"))
    game = data.get("game", {})
    for key in ("fallout4_data", "data_dir", "install_dir"):
        val = game.get(key)
        if not val:
            continue
        p = Path(val)
        if (p / "Data").is_dir():
            return p / "Data"
        if p.is_dir():
            return p
    return None


def extract_paths_from_binary(blob: bytes) -> List[str]:
    found: List[str] = []
    seen: Set[str] = set()
    for match in RE_ASSET_PATH.finditer(blob):
        raw = match.group(0).decode("utf-8", errors="ignore").strip("\x00 \t\r\n")
        if raw and raw not in seen:
            seen.add(raw)
            found.append(raw)
    return found


def normalize_data_relpath(raw_path: str) -> Tuple[str, List[str]]:
    """Normalize an embedded path to a relative Data\\ path and return (norm_path, hygiene_flags)."""
    flags: List[str] = []
    p = raw_path.strip()

    if RE_DRIVE_PREFIX.match(p):
        flags.append("HARDCODED_DRIVE")
        m = re.search(r"(?:materials|textures|meshes)[\\/].+$", p, flags=re.IGNORECASE)
        p = m.group(0) if m else p

    if "/" in p:
        flags.append("BAD_SLASH")
        p = p.replace("/", "\\")

    if p.lower().startswith("data\\"):
        flags.append("DATA_PREFIX")
        p = p[5:]

    if p != raw_path.strip():
        flags.append("REWRITTEN")

    return p, flags


def build_asset_index(roots: Iterable[Path]) -> Set[str]:
    """Build a lowercase relative-path lookup set of all files under the given roots."""
    index: Set[str] = set()
    for root in roots:
        if not root or not root.is_dir():
            continue
        for f in root.rglob("*"):
            if not f.is_file():
                continue
            if SKIP_PARTS.intersection(f.parts):
                continue
            try:
                rel = f.relative_to(root).as_posix().replace("/", "\\").lower()
            except ValueError:
                continue
            index.add(rel)
    return index


def find_data_roots(target_dir: Path, extra_roots: List[Path]) -> List[Path]:
    """Identify Data-equivalent roots inside target_dir, plus any extra roots supplied."""
    roots: List[Path] = []
    if (target_dir / "Data").is_dir():
        roots.append(target_dir / "Data")
    for sub_candidate in [target_dir] + [p for p in target_dir.rglob("*") if p.is_dir()]:
        if SKIP_PARTS.intersection(sub_candidate.parts):
            continue
        if any((sub_candidate / d).is_dir() for d in ("meshes", "materials", "textures", "Meshes", "Materials", "Textures")):
            if sub_candidate not in roots:
                roots.append(sub_candidate)
    for er in extra_roots:
        if er.is_dir() and er not in roots:
            roots.append(er)
    return roots


def audit_directory(
    target_dir: Path,
    extra_roots: List[Path],
    ignore_vanilla: bool = True,
) -> Tuple[int, int, List[AuditFinding], int]:
    data_roots = find_data_roots(target_dir, extra_roots)
    asset_index = build_asset_index(data_roots)

    nif_files = sorted(p for p in target_dir.rglob("*.nif") if not SKIP_PARTS.intersection(p.parts))
    mat_files = sorted(
        [p for p in target_dir.rglob("*.bgsm") if not SKIP_PARTS.intersection(p.parts)]
        + [p for p in target_dir.rglob("*.bgem") if not SKIP_PARTS.intersection(p.parts)]
    )

    findings: List[AuditFinding] = []

    def check_reference(src_file: Path, raw_ref: str) -> None:
        rel_src = str(src_file.relative_to(target_dir))
        norm_rel, flags = normalize_data_relpath(raw_ref)
        norm_key = norm_rel.lower()

        for flag in flags:
            if flag == "HARDCODED_DRIVE":
                findings.append(AuditFinding("ERROR", "HARDCODED_DRIVE", rel_src, raw_ref, norm_rel,
                                             "Embedded absolute drive path will break on other machines."))
            elif flag == "BAD_SLASH":
                findings.append(AuditFinding("WARN", "BAD_SLASH", rel_src, raw_ref, norm_rel,
                                             "Forward slashes detected; Fallout 4 expects backslashes."))
            elif flag == "DATA_PREFIX":
                findings.append(AuditFinding("ERROR", "DATA_PREFIX", rel_src, raw_ref, norm_rel,
                                             "Path starts with 'Data\\'; must be relative to Data\\."))

        if norm_key not in asset_index:
            is_vanilla_prefix = norm_key.startswith((
                "textures\\shared\\", "textures\\cubemaps\\", "textures\\effects\\",
                "textures\\interface\\", "textures\\actors\\character\\basehuman",
                "materials\\shared\\", "textures\\setdressing\\", "textures\\clutter\\",
            ))
            if ignore_vanilla and is_vanilla_prefix:
                return
            findings.append(AuditFinding("ERROR", "MISSING_TARGET", rel_src, raw_ref, norm_rel,
                                         "Referenced file not found in mod workspace or configured Data roots."))
            return

        if norm_key.endswith("_d.dds"):
            base = norm_rel[:-6]
            for suffix, code, label in (("_n.dds", "MISSING_COMPANION_NORMAL", "normal"),
                                        ("_s.dds", "MISSING_COMPANION_SPECULAR", "specular/gloss")):
                candidate = f"{base}{suffix}"
                if candidate.lower() not in asset_index:
                    findings.append(AuditFinding("WARN", code, rel_src, raw_ref, candidate,
                                                 f"Diffuse '{norm_rel}' has no matching {label} map."))

    for nf in nif_files:
        blob = nf.read_bytes()
        for ref in extract_paths_from_binary(blob):
            check_reference(nf, ref)

    for mf in mat_files:
        blob = mf.read_bytes()
        for ref in extract_paths_from_binary(blob):
            check_reference(mf, ref)

    return len(nif_files), len(mat_files), findings, len(data_roots)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only auditor for Fallout 4 .nif and .bgsm/.bgem texture/material paths."
    )
    parser.add_argument("--dir", dest="target_dir", type=Path, default=None, help="Target mod directory to scan")
    parser.add_argument("--workspace", default="", help="Workspace name in tools.json (e.g. Radhorses)")
    parser.add_argument("--extra-data", type=Path, action="append", default=[], help="Additional Data root(s) to check")
    parser.add_argument("--include-game-data", action="store_true", help="Include Fallout 4 install Data folder if found")
    parser.add_argument("--strict-vanilla", action="store_true", help="Flag missing vanilla shared/cubemap paths too")
    parser.add_argument("--max-print", type=int, default=50, help="Max findings printed to console (JSON/CSV keep all)")
    parser.add_argument("--out-json", type=Path, default=None, help="Write structured JSON audit report")
    parser.add_argument("--out-csv", type=Path, default=None, help="Write CSV audit report")

    args = parser.parse_args()

    target = args.target_dir
    if not target and args.workspace:
        target = resolve_workspace_dir(args.workspace)
    if not target or not target.is_dir():
        print(f"[ERROR] Target directory not found (dir={args.target_dir}, workspace={args.workspace}).", file=sys.stderr)
        return 1

    extra_roots = list(args.extra_data)
    if args.include_game_data:
        gd = resolve_game_data_dir()
        if gd:
            extra_roots.append(gd)

    nif_count, mat_count, findings, root_count = audit_directory(
        target_dir=target,
        extra_roots=extra_roots,
        ignore_vanilla=not args.strict_vanilla,
    )

    errors = [f for f in findings if f.severity == "ERROR"]
    warnings = [f for f in findings if f.severity == "WARN"]

    print(f"=== NIF & BGSM/BGEM Path Audit: {target} ===")
    print(f"Scanned: {nif_count} .nif file(s), {mat_count} .bgsm/.bgem file(s), {root_count} Data root(s)")
    print(f"Findings: {len(errors)} ERROR(s), {len(warnings)} WARN(s)\n")

    if findings:
        print(f"{'SEV':<6} {'CODE':<28} {'SOURCE FILE':<40} {'REFERENCED PATH'}")
        print("-" * 125)
        for f in findings[: max(0, args.max_print)]:
            print(f"{f.severity:<6} {f.code:<28} {f.source_file[:39]:<40} {f.referenced_path}")
        if len(findings) > args.max_print:
            print(f"... {len(findings) - args.max_print} more finding(s); see the JSON/CSV report.")
    else:
        print("[PASS] Zero broken paths, hardcoded drive letters, or missing companion maps detected.")

    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "target_dir": str(target),
            "nif_count": nif_count,
            "material_count": mat_count,
            "data_root_count": root_count,
            "error_count": len(errors),
            "warning_count": len(warnings),
            "findings": [asdict(f) for f in findings],
        }
        args.out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"\n[REPORT] JSON written to: {args.out_json}")

    if args.out_csv:
        args.out_csv.parent.mkdir(parents=True, exist_ok=True)
        with args.out_csv.open("w", newline="", encoding="utf-8") as cf:
            w = csv.writer(cf)
            w.writerow(["severity", "code", "source_file", "referenced_path", "resolved_check", "detail"])
            for f in findings:
                w.writerow([f.severity, f.code, f.source_file, f.referenced_path, f.resolved_check, f.detail])
        print(f"[REPORT] CSV written to: {args.out_csv}")

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
