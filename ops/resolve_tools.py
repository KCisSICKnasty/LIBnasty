#!/usr/bin/env python3
"""Resolve Fallout 4 tool paths from D:\\Claude\\tools.json.

Usage:
  py -3 resolve_tools.py --audit
  py -3 resolve_tools.py --tool fo4edit
  py -3 resolve_tools.py --workspace PALADIN
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

DEFAULT_CONFIG = r"D:\Claude\tools.json"


class ToolRegistry:
    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = Path(config_path or DEFAULT_CONFIG)
        self.data = json.loads(self.config_path.read_text(encoding="utf-8"))

    def resolve(self, key: str) -> tuple[str | None, str]:
        spec = self.data["tools"].get(key)
        if spec is None:
            raise KeyError(f"Unknown tool key '{key}'")
        env = os.environ.get(f"FO4_TOOL_{key.upper()}")
        if env and Path(env).exists():
            return env, "ENV"
        for cand in spec.get("candidates", []):
            expanded = os.path.expandvars(cand)
            if Path(expanded).exists():
                return expanded, "CONFIG"
        exe = spec.get("exe", "")
        if exe:
            found = shutil.which(exe)
            if found:
                return found, "PATH"
        return None, "MISSING"

    def workspace(self, name: str) -> str:
        ws = self.data["game"]["workspaces"]
        if name not in ws:
            raise KeyError(f"Unknown workspace '{name}'")
        return ws[name]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=None)
    ap.add_argument("--tool")
    ap.add_argument("--workspace")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    reg = ToolRegistry(a.config)

    if a.workspace:
        print(reg.workspace(a.workspace))
        return 0
    if a.tool:
        path, src = reg.resolve(a.tool)
        if not path:
            print(f"[ERROR] tool '{a.tool}' not found", file=sys.stderr)
            return 1
        print(path)
        return 0

    results = {}
    ok = 0
    for key, spec in sorted(reg.data["tools"].items(), key=lambda kv: kv[1]["id"]):
        path, src = reg.resolve(key)
        ok += bool(path)
        results[key] = {"id": spec["id"], "category": spec["category"], "source": src, "path": path}

    if a.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0

    print(f"Config: {reg.config_path}")
    print(f"{'ID':<4}{'KEY':<22}{'CAT':<12}{'STATUS':<9}{'SOURCE':<9}PATH")
    print("-" * 100)
    for key, info in results.items():
        status = "OK" if info["path"] else "MISSING"
        print(f"{info['id']:<4}{key:<22}{info['category']:<12}{status:<9}{info['source']:<9}{info['path'] or '(not found)'}")
    print("-" * 100)
    print(f"Resolved {ok} / {len(results)} tools.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
