"""Integration test for API response contracts."""

import asyncio
import json

from agents.sub_agents.cost_agent import CostAgent
from agents.sub_agents.doc_agent import DocAgent
from agents.sub_agents.edge_case_agent import EdgeCaseAgent
from agents.sub_agents.planner_agent import PlannerAgent


def _fake_result(agent_name: str, output: str):
    return {
        "agent_name": agent_name,
        "output": output,
        "success": bool(output),
        "error": None,
    }


def test_plan_endpoint_returns_same_shape(monkeypatch):
    """Verify that /plan returns the same JSON structure as before."""
    from src.api.main import PlanRequest, plan

    monkeypatch.setattr(
        PlannerAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("planner", "plan-output"),
    )
    monkeypatch.setattr(
        CostAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("cost", "cost-output"),
    )
    monkeypatch.setattr(
        EdgeCaseAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("edge_case", "edges-output"),
    )
    monkeypatch.setattr(
        DocAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("doc", "prd-output"),
    )

    request = PlanRequest(user_id="test", thread_id="t1", message="plan it")
    response = plan(request)

    assert all(k in response for k in ["plan", "cost", "edges", "prd"])
    assert response["plan"] == "plan-output"
    assert response["cost"] == "cost-output"
    assert response["edges"] == "edges-output"
    assert response["prd"] == "prd-output"


def test_plan_stream_emits_status_events(monkeypatch):
    """Verify /plan/stream yields NDJSON started/done events per planning node."""
    from src.api.main import PlanRequest, plan_stream

    monkeypatch.setattr(
        PlannerAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("planner", "plan-output"),
    )
    monkeypatch.setattr(
        CostAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("cost", "cost-output"),
    )
    monkeypatch.setattr(
        EdgeCaseAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("edge_case", "edges-output"),
    )
    monkeypatch.setattr(
        DocAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("doc", "prd-output"),
    )

    request = PlanRequest(user_id="test", thread_id="t2", message="plan it")
    response = plan_stream(request)

    async def collect_lines():
        """Drain the StreamingResponse async body iterator."""
        return [
            line
            async for line in response.body_iterator
            if line and line.strip()
        ]

    events = [json.loads(line) for line in asyncio.run(collect_lines())]

    for node in ("planner", "cost", "edge_case", "doc"):
        statuses = [e["status"] for e in events if e.get("node") == node]
        assert "started" in statuses, f"missing started for {node}"
        assert "done" in statuses, f"missing done for {node}"

    done = {
        e["node"]: e.get("data", {})
        for e in events
        if e.get("status") == "done"
    }
    assert done["planner"]["plan"] == "plan-output"
    assert done["cost"]["cost"] == "cost-output"
    assert done["edge_case"]["edges"] == "edges-output"
    assert done["doc"]["prd"] == "prd-output"
