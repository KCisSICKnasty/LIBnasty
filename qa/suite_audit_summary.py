#!/usr/bin/env python3
"""Read-only CLI summary of plugin counts, ESL flags, and collision risks across
Radhorses, Bad Blood, PALADIN, and FCOMiC in suite-index.duckdb.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

try:
    import duckdb
except ImportError as exc:
    sys.stderr.write("ERROR: 'duckdb' package is required. Install with: pip install duckdb\n")
    raise SystemExit(1) from exc

TARGET_PROJECTS: list[tuple[str, list[str]]] = [
    ("Radhorses", ["radhorse", "reinhorse", "headhorse", "gunpowder", "a.b.b.y", "abby"]),
    ("Bad Blood", ["bad blood", "badblood", "el ha", "urag", "rivals"]),
    ("PALADIN", ["paladin"]),
    ("FCOMiC", ["fcomic", "f-comic"]),
]


def discover_tables(con: duckdb.DuckDBPyConnection) -> dict[str, list[str]]:
    rows = con.execute(
        """
        SELECT table_schema, table_name
        FROM information_schema.tables
        WHERE table_schema NOT IN ('information_schema', 'pg_catalog')
        ORDER BY table_schema, table_name
        """
    ).fetchall()
    tables: dict[str, list[str]] = {}
    for schema, name in rows:
        qualified = f"{schema}.{name}" if schema != "main" else name
        cols = [
            r[0]
            for r in con.execute(f"DESCRIBE {qualified}").fetchall()
        ]
        tables[qualified] = cols
    return tables


def pick_table(tables: dict[str, list[str]], candidates: list[str]) -> tuple[str | None, list[str]]:
    lowered = {t.lower(): (t, cols) for t, cols in tables.items()}
    for cand in candidates:
        for lt, pair in lowered.items():
            if cand in lt:
                return pair
    for t, cols in tables.items():
        return t, cols
    return None, []


def find_col(cols: list[str], substrings: list[str]) -> str | None:
    lower_map = {c.lower(): c for c in cols}
    for sub in substrings:
        for lc, orig in lower_map.items():
            if sub == lc or sub in lc:
                return orig
    return None


def classify_project(text: str) -> str | None:
    low = (text or "").lower()
    for proj_name, keywords in TARGET_PROJECTS:
        if any(kw in low for kw in keywords):
            return proj_name
    return None


def is_esl_value(val: Any, plugin_name: str = "") -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return int(val) != 0
    if val is not None:
        s = str(val).strip().lower()
        if s in {"1", "true", "yes", "y", "esl", "light", "fe"}:
            return True
    return plugin_name.lower().endswith(".esl")


def analyze_db(db_path: Path, project_filter: str | None = None) -> dict[str, Any]:
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        tables = discover_tables(con)
        if not tables:
            return {
                "db_path": str(db_path),
                "error": "No user tables found in suite-index.duckdb",
                "projects": {},
            }

        plugin_tbl, plugin_cols = pick_table(
            tables, ["plugin", "mod", "file", "master", "header", "record"]
        )
        assert plugin_tbl is not None

        col_plugin = find_col(plugin_cols, ["plugin_name", "plugin", "filename", "file_name", "name", "mod_name", "path"])
        col_project = find_col(plugin_cols, ["project", "suite", "mod_group", "pack", "source"])
        col_esl = find_col(plugin_cols, ["is_esl", "esl_flag", "esl", "light_master", "is_light", "flag_esl"])
        col_formid = find_col(plugin_cols, ["form_id", "formid", "local_form_id", "record_id", "id"])
        col_override = find_col(plugin_cols, ["override_count", "overrides", "is_override", "conflict", "collision"])

        select_cols = [c for c in [col_plugin, col_project, col_esl, col_formid, col_override] if c]
        if not select_cols:
            select_cols = plugin_cols[: min(6, len(plugin_cols))]

        rows = con.execute(f"SELECT {', '.join(select_cols)} FROM {plugin_tbl}").fetchall()

        proj_stats: dict[str, dict[str, Any]] = {}
        for name, _ in TARGET_PROJECTS:
            if project_filter and name.lower() != project_filter.lower():
                continue
            proj_stats[name] = {
                "plugins": set(),
                "esl_plugins": set(),
                "non_esl_plugins": set(),
                "row_count": 0,
                "formids": {},
                "high_risk_collisions": 0,
                "medium_risk_shared": 0,
            }

        global_formid_owners: dict[str, set[tuple[str, str]]] = {}

        for r in rows:
            rec = dict(zip(select_cols, r))
            raw_proj = str(rec.get(col_project) or "") if col_project else ""
            raw_plug = str(rec.get(col_plugin) or "") if col_plugin else ""
            proj = classify_project(f"{raw_proj} {raw_plug}")
            if not proj or proj not in proj_stats:
                continue

            st = proj_stats[proj]
            st["row_count"] += 1

            plug_label = raw_plug.strip() or f"<row:{st['row_count']}>"
            esl_flag = is_esl_value(rec.get(col_esl) if col_esl else None, plug_label)

            if raw_plug.strip():
                st["plugins"].add(plug_label)
                if esl_flag:
                    st["esl_plugins"].add(plug_label)
                else:
                    st["non_esl_plugins"].add(plug_label)

            if col_formid and rec.get(col_formid) is not None:
                fid = str(rec[col_formid]).strip()
                if fid:
                    st["formids"].setdefault(fid, set()).add(plug_label)
                    global_formid_owners.setdefault(fid, set()).add((proj, plug_label))

            if col_override and rec.get(col_override) is not None:
                try:
                    ov_val = int(rec[col_override])
                    if ov_val > 0:
                        st["medium_risk_shared"] += 1
                except (TypeError, ValueError):
                    if str(rec[col_override]).strip().lower() in {"true", "1", "yes", "conflict", "collision"}:
                        st["medium_risk_shared"] += 1

        summary_projects: dict[str, Any] = {}
        for proj, st in proj_stats.items():
            intra_collisions = sum(1 for owners in st["formids"].values() if len(owners) > 1)
            cross_collisions = 0
            for fid, local_owners in st["formids"].items():
                all_owners = global_formid_owners.get(fid, set())
                other_projects = {p for (p, _) in all_owners if p != proj}
                if other_projects:
                    cross_collisions += 1

            total_risk = intra_collisions + cross_collisions + st["high_risk_collisions"]
            if total_risk > 0:
                risk_level = "HIGH"
            elif st["medium_risk_shared"] > 0 or len(st["non_esl_plugins"]) > 0:
                risk_level = "MEDIUM"
            else:
                risk_level = "LOW"

            summary_projects[proj] = {
                "plugin_count": len(st["plugins"]),
                "esl_count": len(st["esl_plugins"]),
                "non_esl_count": len(st["non_esl_plugins"]),
                "indexed_rows": st["row_count"],
                "intra_project_formid_overlaps": intra_collisions,
                "cross_project_formid_overlaps": cross_collisions,
                "override_or_conflict_hits": st["medium_risk_shared"],
                "collision_risk": risk_level,
                "sample_plugins": sorted(st["plugins"])[:8],
            }

        return {
            "db_path": str(db_path),
            "queried_table": plugin_tbl,
            "discovered_tables": list(tables.keys()),
            "projects": summary_projects,
        }
    finally:
        con.close()


def print_report(report: dict[str, Any]) -> None:
    print(f"Database : {report.get('db_path')}")
    if "error" in report:
        print(f"Error    : {report['error']}")
        return

    print(f"Table    : {report.get('queried_table')}")
    print(f"Tables   : {', '.join(report.get('discovered_tables', []))}\n")

    header = (
        f"{'Project':<12} | {'Plugins':>7} | {'ESL':>5} | {'Non-ESL':>7} | "
        f"{'Rows':>7} | {'Intra-ID':>8} | {'Cross-ID':>8} | {'Risk':<6}"
    )
    print(header)
    print("-" * len(header))

    for proj, data in report.get("projects", {}).items():
        print(
            f"{proj:<12} | {data['plugin_count']:>7} | {data['esl_count']:>5} | "
            f"{data['non_esl_count']:>7} | {data['indexed_rows']:>7} | "
            f"{data['intra_project_formid_overlaps']:>8} | {data['cross_project_formid_overlaps']:>8} | "
            f"{data['collision_risk']:<6}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Summarize plugin counts, ESL flags, and collision risks in suite-index.duckdb."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=get_path("duckdb_path", "suite-index.duckdb"),
        help="Path to suite-index.duckdb",
    )
    parser.add_argument(
        "--project",
        type=str,
        default=None,
        help="Optional single project filter (Radhorses, Bad Blood, PALADIN, FCOMiC)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON instead of a table",
    )
    args = parser.parse_args()

    if not args.db.exists():
        sys.stderr.write(f"ERROR: Database not found: {args.db}\n")
        return 2

    report = analyze_db(args.db, project_filter=args.project)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
