#!/usr/bin/env python3
"""
Read-only PydanticAI auditor connected to suite-index.duckdb to check ESL flags,
ESL local FormID bounds (0x800..0xFFF), and record/FormID collisions.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from config.libnasty_paths import get_path

try:
    import duckdb
except ImportError as exc:
    sys.stderr.write("ERROR: 'duckdb' is required. Install with: pip install duckdb\n")
    raise SystemExit(1) from exc

try:
    from pydantic import BaseModel, Field
    from pydantic_ai import Agent, RunContext
    from pydantic_ai.models.test import TestModel
except ImportError as exc:
    sys.stderr.write("ERROR: 'pydantic-ai' is required. Install with: pip install pydantic-ai\n")
    raise SystemExit(1) from exc


ESL_MIN_FORMID = 0x800
ESL_MAX_FORMID = 0xFFF


@dataclass
class AuditDeps:
    db_path: Path
    project_filter: str | None = None


class FormIdIssue(BaseModel):
    plugin: str = Field(description="Plugin filename or identifier")
    project: str = Field(description="Associated project or suite name")
    form_id_hex: str = Field(description="Normalized hex FormID string, e.g. 0x000801")
    local_id_int: int | None = Field(default=None, description="Parsed lower 24-bit / local FormID integer")
    issue_type: Literal["OUT_OF_ESL_BOUNDS", "ESL_COLLISION", "RECORD_COLLISION", "MISSING_ESL_FLAG"]
    severity: Literal["HIGH", "MEDIUM", "LOW"]
    conflicting_plugins: list[str] = Field(default_factory=list)
    detail: str


class EslAuditReport(BaseModel):
    database_path: str
    queried_table: str
    total_rows_inspected: int = Field(ge=0)
    esl_plugins_checked: int = Field(ge=0)
    out_of_bounds_count: int = Field(ge=0)
    collision_count: int = Field(ge=0)
    overall_status: Literal["PASS", "WARN", "FAIL"]
    issues: list[FormIdIssue] = Field(default_factory=list)
    summary: str


def _discover_table_and_cols(con: duckdb.DuckDBPyConnection) -> tuple[str, list[str]]:
    rows = con.execute(
        """
        SELECT table_schema, table_name
        FROM information_schema.tables
        WHERE table_schema NOT IN ('information_schema', 'pg_catalog')
        ORDER BY table_schema, table_name
        """
    ).fetchall()
    if not rows:
        raise RuntimeError("No user tables found in suite-index.duckdb")

    preferred = [f"{s}.{n}" if s != "main" else n for s, n in rows]
    for cand in ("plugin", "record", "form", "mod", "file"):
        for tbl in preferred:
            if cand in tbl.lower():
                cols = [r[0] for r in con.execute(f"DESCRIBE {tbl}").fetchall()]
                return tbl, cols

    first_tbl = preferred[0]
    cols = [r[0] for r in con.execute(f"DESCRIBE {first_tbl}").fetchall()]
    return first_tbl, cols


def _find_col(cols: list[str], candidates: list[str]) -> str | None:
    lower_map = {c.lower(): c for c in cols}
    for cand in candidates:
        for lc, orig in lower_map.items():
            if cand == lc or cand in lc:
                return orig
    return None


def _parse_formid(raw: Any) -> tuple[int | None, str]:
    if raw is None:
        return None, "0x000000"
    if isinstance(raw, int):
        local = raw & 0x00FFFFFF
        return local, f"0x{local:06X}"
    s = str(raw).strip()
    m = re.search(r"(?:0x)?([0-9a-fA-F]{1,8})", s)
    if not m:
        return None, s or "UNKNOWN"
    val = int(m.group(1), 16)
    local = val & 0x00FFFFFF
    return local, f"0x{local:06X}"


def _is_esl(val: Any, plugin_name: str) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return int(val) != 0
    if val is not None:
        s = str(val).strip().lower()
        if s in {"1", "true", "yes", "y", "esl", "light", "fe", "0x200"}:
            return True
    return plugin_name.lower().endswith(".esl")


def run_deterministic_esl_scan(db_path: Path, project_filter: str | None = None) -> dict[str, Any]:
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        tbl, cols = _discover_table_and_cols(con)
        c_plugin = _find_col(cols, ["plugin_name", "plugin", "filename", "file_name", "name", "mod_name"])
        c_project = _find_col(cols, ["project", "suite", "mod_group", "pack", "source"])
        c_esl = _find_col(cols, ["is_esl", "esl_flag", "esl", "light_master", "flag_esl"])
        c_formid = _find_col(cols, ["form_id", "formid", "local_form_id", "record_id"])
        c_rectype = _find_col(cols, ["record_type", "signature", "rec_type", "type"])

        sel = [c for c in [c_plugin, c_project, c_esl, c_formid, c_rectype] if c]
        if not sel:
            sel = cols[: min(5, len(cols))]

        raw_rows = con.execute(f"SELECT {', '.join(sel)} FROM {tbl}").fetchall()
        rows: list[dict[str, Any]] = []
        for r in raw_rows:
            rec = dict(zip(sel, r))
            proj_val = str(rec.get(c_project) or "") if c_project else ""
            plug_val = str(rec.get(c_plugin) or "") if c_plugin else ""
            if project_filter:
                pf = project_filter.lower()
                if pf not in proj_val.lower() and pf not in plug_val.lower():
                    continue
            rows.append(rec)

        issues: list[dict[str, Any]] = []
        esl_plugins: set[str] = set()
        formid_map: dict[tuple[str, str], list[tuple[str, str]]] = {}

        for rec in rows:
            plug = str(rec.get(c_plugin) or "<unknown_plugin>").strip()
            proj = str(rec.get(c_project) or "<unassigned>").strip()
            rtype = str(rec.get(c_rectype) or "ANY").strip()
            esl_flag = _is_esl(rec.get(c_esl) if c_esl else None, plug)
            if esl_flag:
                esl_plugins.add(plug)

            local_id, fid_hex = _parse_formid(rec.get(c_formid) if c_formid else None)
            if esl_flag and local_id is not None:
                if not (ESL_MIN_FORMID <= local_id <= ESL_MAX_FORMID):
                    issues.append({
                        "plugin": plug,
                        "project": proj,
                        "form_id_hex": fid_hex,
                        "local_id_int": local_id,
                        "issue_type": "OUT_OF_ESL_BOUNDS",
                        "severity": "HIGH",
                        "conflicting_plugins": [],
                        "detail": (
                            f"ESL plugin '{plug}' uses FormID {fid_hex} ({local_id:#x}), outside "
                            f"Fallout 4 ESL range 0x{ESL_MIN_FORMID:03X}..0x{ESL_MAX_FORMID:03X}."
                        ),
                    })

            if c_formid and rec.get(c_formid) is not None:
                formid_map.setdefault((fid_hex, rtype), []).append((proj, plug))

        for (fid_hex, rtype), owners in formid_map.items():
            unique_plugs = sorted({p for _, p in owners})
            if len(unique_plugs) > 1:
                for proj, plug in owners:
                    others = [p for p in unique_plugs if p != plug]
                    issues.append({
                        "plugin": plug,
                        "project": proj,
                        "form_id_hex": fid_hex,
                        "local_id_int": int(fid_hex, 16) if fid_hex.startswith("0x") else None,
                        "issue_type": "RECORD_COLLISION",
                        "severity": "MEDIUM",
                        "conflicting_plugins": others,
                        "detail": f"FormID {fid_hex} ({rtype}) also appears in: {', '.join(others)}.",
                    })

        oobs = sum(1 for i in issues if i["issue_type"] == "OUT_OF_ESL_BOUNDS")
        cols_cnt = sum(1 for i in issues if i["issue_type"] == "RECORD_COLLISION")
        status = "FAIL" if oobs > 0 else ("WARN" if cols_cnt > 0 else "PASS")

        return {
            "database_path": str(db_path),
            "queried_table": tbl,
            "total_rows_inspected": len(rows),
            "esl_plugins_checked": len(esl_plugins),
            "out_of_bounds_count": oobs,
            "collision_count": cols_cnt,
            "overall_status": status,
            "issues": issues[:200],
        }
    finally:
        con.close()


def build_agent(model_spec: str) -> Agent[AuditDeps, EslAuditReport]:
    model: Any = TestModel() if model_spec.strip().lower() in {"test", "testmodel", "offline"} else model_spec
    agent: Agent[AuditDeps, EslAuditReport] = Agent(
        model,
        deps_type=AuditDeps,
        output_type=EslAuditReport,
        instructions=(
            "You are a read-only Fallout 4 modding audit agent connected to suite-index.duckdb. "
            "Call `scan_duckdb_esl_bounds_and_collisions` once to inspect ESL flags, ESL local FormID bounds "
            "(0x800 through 0xFFF), and overlapping FormIDs/records across plugins. "
            "Return a concise, accurate EslAuditReport without mutating any files or database tables."
        ),
    )

    @agent.tool
    def scan_duckdb_esl_bounds_and_collisions(ctx: RunContext[AuditDeps]) -> dict[str, Any]:
        """Run a read-only ESL FormID bound and record collision scan against suite-index.duckdb."""
        return run_deterministic_esl_scan(ctx.deps.db_path, ctx.deps.project_filter)

    return agent


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit ESL FormID bounds (0x800..0xFFF) and record collisions in suite-index.duckdb via PydanticAI."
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
        help="Optional project filter (e.g. Radhorses, Bad Blood, PALADIN, FCOMiC)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=os.environ.get("FO4_AUDIT_MODEL", "test"),
        help="PydanticAI model string (e.g. 'test' for offline deterministic run, or 'openai:gpt-4o-mini')",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full structured JSON output",
    )
    args = parser.parse_args()

    if not args.db.exists():
        sys.stderr.write(f"ERROR: Database not found: {args.db}\n")
        return 2

    agent = build_agent(args.model)
    prompt = (
        f"Audit ESL FormID bounds (0x800..0xFFF) and record collisions in {args.db}"
        + (f" for project '{args.project}'." if args.project else " across all indexed projects.")
    )
    result = agent.run_sync(prompt, deps=AuditDeps(db_path=args.db, project_filter=args.project))
    report: EslAuditReport = result.output

    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        print(f"Status        : {report.overall_status}")
        print(f"Database      : {report.database_path} ({report.queried_table})")
        print(f"Rows Scanned  : {report.total_rows_inspected} | ESL Plugins: {report.esl_plugins_checked}")
        print(f"Out-of-Bounds : {report.out_of_bounds_count} | Collisions: {report.collision_count}")
        if report.summary:
            print(f"Summary       : {report.summary}")
        for item in report.issues[:25]:
            print(f"  [{item.severity}] {item.issue_type} | {item.plugin} | {item.form_id_hex} -> {item.detail}")

    return 1 if report.overall_status == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
