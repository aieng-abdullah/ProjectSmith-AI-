"""Integration tests for API contracts, auth, rate limiting, and IDOR closure."""

import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agents.sub_agents.cost_agent import CostAgent
from agents.sub_agents.doc_agent import DocAgent
from agents.sub_agents.edge_case_agent import EdgeCaseAgent
from agents.sub_agents.planner_agent import PlannerAgent
from api.auth import require_user
from api.main import app, limiter


def _fake_result(agent_name: str, output: str):
    """Build a SubAgentResult-shaped dict for mocked agents."""
    return {
        "agent_name": agent_name,
        "output": output,
        "success": bool(output),
        "error": None,
    }


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    """Isolate in-memory rate-limit counters between tests."""
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def client(monkeypatch):
    """TestClient with auth overridden to 'test-user' and keep-alive disabled."""
    async def _noop():
        """Stand-in keep-alive so the TestClient lifespan stays quiet."""
        return

    monkeypatch.setattr("api.main.keep_alive", _noop)
    app.dependency_overrides[require_user] = lambda: "test-user"
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _mock_pipeline(monkeypatch):
    """Mock all four planning agents with deterministic outputs."""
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


def test_plan_endpoint_returns_same_shape(client, monkeypatch):
    """Verify /plan returns plan/cost/edges/prd with auth-derived identity."""
    _mock_pipeline(monkeypatch)

    resp = client.post("/plan", json={"thread_id": "t1", "message": "plan it"})

    assert resp.status_code == 200
    body = resp.json()
    assert all(k in body for k in ["plan", "cost", "edges", "prd"])
    assert body["plan"] == "plan-output"
    assert body["cost"] == "cost-output"
    assert body["edges"] == "edges-output"
    assert body["prd"] == "prd-output"


def test_plan_stream_emits_status_events(client, monkeypatch):
    """Verify /plan/stream yields NDJSON started/done events per planning node."""
    _mock_pipeline(monkeypatch)

    resp = client.post(
        "/plan/stream", json={"thread_id": "t2", "message": "plan it"}
    )

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/x-ndjson")
    events = [
        json.loads(line) for line in resp.text.splitlines() if line.strip()
    ]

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


def test_endpoints_reject_missing_token(monkeypatch):
    """401 when no Authorization header is sent (no dependency override)."""
    async def _noop():
        """Stand-in keep-alive so the TestClient lifespan stays quiet."""
        return

    monkeypatch.setattr("api.main.keep_alive", _noop)
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        resp = c.post("/chat", json={"thread_id": "t", "message": "hi"})

    assert resp.status_code == 401


def test_memory_endpoint_idor_closed(client, monkeypatch):
    """GET /memory uses the JWT sub; the old /memory/{user_id} path is gone."""
    captured = {}
    monkeypatch.setattr(
        "api.main.list_memories",
        lambda uid: captured.setdefault("user", uid) or [],
    )
    app.dependency_overrides[require_user] = lambda: "user-a"

    path_resp = client.get("/memory/user-b")
    resp = client.get("/memory")

    assert path_resp.status_code == 404
    assert resp.status_code == 200
    assert captured["user"] == "user-a"


def test_me_returns_token_sub(client, monkeypatch):
    """GET /me returns the authenticated id plus profile (None when absent)."""
    monkeypatch.setattr("api.main.get_profile", lambda uid: None)

    resp = client.get("/me")

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == "test-user"
    assert body["profile"] is None


def test_chat_rate_limit_10_per_minute(client, monkeypatch):
    """11th /chat within a minute returns 429."""
    mock_graph = Mock()
    mock_graph.invoke.return_value = {"messages": [AIMessage(content="hi")]}
    monkeypatch.setattr("api.main.graph", mock_graph)
    monkeypatch.setattr("api.main.load_memories", lambda *a, **k: "")

    for _ in range(10):
        resp = client.post("/chat", json={"thread_id": "t", "message": "hi"})
        assert resp.status_code == 200

    resp = client.post("/chat", json={"thread_id": "t", "message": "hi"})
    assert resp.status_code == 429
    assert resp.json()["detail"] == "Rate limit exceeded"


def test_chat_stream_emits_delta_and_done(client, monkeypatch):
    """Verify /chat/stream yields NDJSON token deltas then a done event."""
    mock_graph = Mock()
    mock_graph.stream.return_value = iter(
        [
            {"node": "chat", "status": "delta", "data": {"text": "Hel"}},
            {"node": "chat", "status": "delta", "data": {"text": "lo"}},
        ]
    )
    monkeypatch.setattr("api.main.graph", mock_graph)
    monkeypatch.setattr("api.main.load_memories", lambda *a, **k: "")

    resp = client.post("/chat/stream", json={"thread_id": "t", "message": "hi"})

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/x-ndjson")
    events = [
        json.loads(line) for line in resp.text.splitlines() if line.strip()
    ]
    deltas = [e for e in events if e.get("status") == "delta"]
    done = [e for e in events if e.get("status") == "done"]
    assert len(deltas) == 2
    assert done and done[-1]["data"]["text"] == "Hello"


def test_plan_export_returns_pdf(client):
    """POST /plan/export returns a PDF attachment."""
    resp = client.post(
        "/plan/export",
        json={
            "plan": "plan text",
            "cost": "cost text",
            "edges": "edge text",
            "prd": "prd text",
            "idea": "my app",
        },
    )

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert "project_brief.pdf" in resp.headers["content-disposition"]
    assert resp.content[:4] == b"%PDF"
