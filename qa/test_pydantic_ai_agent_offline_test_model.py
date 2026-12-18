"""Offline PydanticAI tests.

`TestModel` never emits tool calls, so any assertion about tool execution made
against it is vacuous. These tests drive the agent with `FunctionModel`, which
lets us script real tool calls and then inspect the tool return payload.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import duckdb
import pytest
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from config.libnasty_paths import get_path

CLAUDE_ROOT = get_path("workspace_root", ".")
if str(CLAUDE_ROOT) not in sys.path:
    sys.path.insert(0, str(CLAUDE_ROOT))

import esl_formid_audit_agent as audit_mod


def make_scripted_model(tool_name: str = "inspect_audit_rows") -> FunctionModel:
    state = {"calls": 0}

    def model_fn(messages, info: AgentInfo):
        if state["calls"] < 2:
            state["calls"] += 1
            call_idx = state["calls"]
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        tool_name=tool_name,
                        args={"batch_index": call_idx},
                        tool_call_id=f"call_{call_idx}",
                    )
                ]
            )
        return ModelResponse(parts=[TextPart(content="Audit row inspection complete.")])

    return FunctionModel(model_fn)


def test_pydantic_ai_agent_offline_function_model():
    metrics = {"total_rows_inspected": 0}
    agent = Agent(make_scripted_model(), deps_type=dict)

    @agent.tool
    def inspect_audit_rows(ctx, batch_index: int) -> dict:
        ctx.deps["total_rows_inspected"] += 1
        return {"batch_index": batch_index, "rows": 1}

    result = agent.run_sync("Run offline audit check", deps=metrics)
    assert result.output == "Audit row inspection complete."
    assert metrics["total_rows_inspected"] == 2


def test_real_scan_tool_runs_against_duckdb(tmp_path: Path) -> None:
    """The production scan tool actually executes and reports real row counts."""
    db_file = tmp_path / "scan.duckdb"
    con = duckdb.connect(str(db_file))
    con.execute(
        """
        CREATE TABLE plugin_records (
            plugin_name VARCHAR,
            project VARCHAR,
            is_esl BOOLEAN,
            form_id VARCHAR,
            record_type VARCHAR
        )
        """
    )
    con.executemany(
        "INSERT INTO plugin_records VALUES (?, ?, ?, ?, ?)",
        [
            ("Radhorses_Light.esp", "Radhorses", True, "0x000900", "NPC_"),
            ("Radhorses_Heavy.esp", "Radhorses", False, "0x001234", "NPC_"),
        ],
    )
    con.close()

    state = {"scanned": False}

    def model_fn(messages, info: AgentInfo):
        if not state["scanned"]:
            state["scanned"] = True
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        tool_name="scan_duckdb_esl_bounds_and_collisions",
                        args={},
                        tool_call_id="scan_1",
                    )
                ]
            )
        report = {
            "database_path": str(db_file),
            "queried_table": "plugin_records",
            "total_rows_inspected": 2,
            "esl_plugins_checked": 1,
            "out_of_bounds_count": 0,
            "collision_count": 0,
            "overall_status": "PASS",
            "issues": [],
            "summary": "Scripted final result.",
        }
        return ModelResponse(
            parts=[
                ToolCallPart(
                    tool_name="final_result",
                    args=report,
                    tool_call_id="final_1",
                )
            ]
        )

    agent = audit_mod.build_agent("test")
    with agent.override(model=FunctionModel(model_fn)):
        res = agent.run_sync(
            "Audit Radhorses.",
            deps=audit_mod.AuditDeps(db_path=db_file, project_filter="Radhorses"),
        )

    assert state["scanned"] is True
    returns = [
        part
        for msg in res.all_messages()
        for part in getattr(msg, "parts", [])
        if isinstance(part, ToolReturnPart)
    ]
    scan_returns = [
        p for p in returns if p.tool_name == "scan_duckdb_esl_bounds_and_collisions"
    ]
    assert scan_returns, f"scan tool never returned; tool returns seen: {[(p.tool_name) for p in returns]}"

    payload: Any = scan_returns[0].content
    assert payload["total_rows_inspected"] == 2
    assert payload["esl_plugins_checked"] == 1
    assert payload["overall_status"] == "PASS"
    assert res.output.total_rows_inspected == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
