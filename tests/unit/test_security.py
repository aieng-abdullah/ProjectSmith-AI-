"""Security regression tests: auth, IDOR, rate limits, input caps, error hygiene."""

from unittest.mock import Mock

import jwt
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agents.sub_agents.cost_agent import CostAgent
from agents.sub_agents.doc_agent import DocAgent
from agents.sub_agents.edge_case_agent import EdgeCaseAgent
from agents.sub_agents.planner_agent import PlannerAgent
from api.auth import require_user
from api.main import app, limiter

SECRET = "test-jwt-secret-0123456789abcdef0123456789"


def _fake_result(agent_name: str, output: str):
    """Build a SubAgentResult-shaped dict for mocked agents."""
    return {
        "agent_name": agent_name,
        "output": output,
        "success": bool(output),
        "error": None,
        "latency_ms": 1.0,
    }


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    """Isolate in-memory rate-limit counters between tests."""
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def client(monkeypatch):
    """TestClient with auth overridden and keep-alive disabled."""
    async def _noop():
        """Stand-in keep-alive so the TestClient lifespan stays quiet."""
        return

    monkeypatch.setattr("api.main.keep_alive", _noop)
    app.dependency_overrides[require_user] = lambda: "test-user"
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def raw_client(monkeypatch):
    """TestClient with NO auth override (exercises real require_user)."""
    async def _noop():
        """Stand-in keep-alive so the TestClient lifespan stays quiet."""
        return

    monkeypatch.setattr("api.main.keep_alive", _noop)
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        yield c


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


# --- S1: auth / IDOR / rate limit ---

def test_all_data_endpoints_reject_missing_token(raw_client):
    """Every data endpoint requires Bearer token."""
    payload = {"thread_id": "t", "message": "hi"}
    for path in ("/chat", "/chat/stream", "/plan", "/plan/stream"):
        resp = raw_client.post(path, json=payload)
        assert resp.status_code == 401, f"{path} should 401 without token"
        body = resp.json()
        detail = str(body.get("detail", "")).lower()
        assert "internal" not in detail
        assert "traceback" not in detail
    resp = raw_client.get("/memory")
    assert resp.status_code == 401, "/memory should 401 without token"


def test_client_cannot_forge_user_id(client, monkeypatch):
    """Client-supplied user_id in body is ignored; identity comes from JWT sub."""
    captured = {}
    monkeypatch.setattr(
        "api.main.list_memories",
        lambda uid: captured.setdefault("user", uid) or [],
    )
    resp = client.get(
        "/memory",
        params={"user_id": "attacker"},
    )
    assert resp.status_code == 200
    assert captured["user"] == "test-user"


def test_memory_path_idor_404(client):
    """Legacy /memory/{user_id} path is gone → 404, not data leak."""
    assert client.get("/memory/user-b").status_code == 404


def test_rate_limit_returns_429(client, monkeypatch):
    """11th /chat within a minute → 429 with generic detail."""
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


# --- S6: JWT algorithm / signature / issuer ---

def test_hs256_accepted_only_with_secret(monkeypatch):
    """HS256 path only runs when SUPABASE_JWT_SECRET is set."""
    from types import SimpleNamespace

    from api.auth import get_claims

    monkeypatch.setattr(
        "api.auth.settings",
        SimpleNamespace(SUPABASE_JWT_SECRET=SECRET, SUPABASE_URL=""),
    )
    token = jwt.encode({"sub": "u1"}, SECRET, algorithm="HS256")
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": [(b"authorization", f"Bearer {token}".encode())],
        "client": ("127.0.0.1", 12345),
        "server": ("test", 80),
    }
    from fastapi import Request

    claims = get_claims(Request(scope))
    assert claims["sub"] == "u1"


def test_hs256_wrong_secret_rejects(monkeypatch):
    """HS256 with wrong secret → 401 Invalid token."""
    from types import SimpleNamespace

    from api.auth import get_claims
    from fastapi import HTTPException, Request

    monkeypatch.setattr(
        "api.auth.settings",
        SimpleNamespace(SUPABASE_JWT_SECRET=SECRET, SUPABASE_URL=""),
    )
    token = jwt.encode({"sub": "u1"}, "wrong-secret", algorithm="HS256")
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": [(b"authorization", f"Bearer {token}".encode())],
        "client": ("127.0.0.1", 12345),
        "server": ("test", 80),
    }
    with pytest.raises(HTTPException) as exc:
        get_claims(Request(scope))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid token"


def test_hs256_without_secret_falls_through_to_jwks(monkeypatch):
    """HS256 without secret set must not use empty-key HS256 verify."""
    import base64
    import json as _json
    from types import SimpleNamespace

    from api.auth import get_claims
    from fastapi import HTTPException, Request

    monkeypatch.setattr(
        "api.auth.settings",
        SimpleNamespace(SUPABASE_JWT_SECRET="", SUPABASE_URL=""),
    )
    # Craft a valid-looking HS256 token with empty key without using jwt.encode
    # (PyJWT refuses empty HMAC keys at encode time).
    def _b64(data: dict) -> str:
        raw = _json.dumps(data, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    token = f"{_b64({'alg': 'HS256', 'typ': 'JWT'})}.{_b64({'sub': 'u1'})}.sig"
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": [(b"authorization", f"Bearer {token}".encode())],
        "client": ("127.0.0.1", 12345),
        "server": ("test", 80),
    }
    with pytest.raises(HTTPException) as exc:
        get_claims(Request(scope))
    # Falls through to JWKS; empty SUPABASE_URL makes JWKS fail → still 401
    assert exc.value.status_code == 401


def test_alg_none_token_rejects(raw_client):
    """alg=none must never authenticate."""
    import base64
    import json as _json

    header = base64.urlsafe_b64encode(
        _json.dumps({"alg": "none"}).encode()
    ).rstrip(b"=").decode()
    payload = base64.urlsafe_b64encode(
        _json.dumps({"sub": "attacker"}).encode()
    ).rstrip(b"=").decode()
    token = f"{header}.{payload}."
    resp = raw_client.get(
        "/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 401


# --- S3: input length caps ---

def test_chat_message_too_long_rejected(client):
    """message > 20k chars → 400, not a 500 or silent truncation."""
    resp = client.post(
        "/chat",
        json={"thread_id": "t", "message": "x" * 20_001},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "message too long"


def test_chat_conversation_too_long_rejected(client):
    """conversation > 20k chars → 400."""
    resp = client.post(
        "/chat",
        json={
            "thread_id": "t",
            "message": "hi",
            "conversation": "c" * 20_001,
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "conversation too long"


def test_plan_message_too_long_rejected(client):
    """/plan rejects oversized message before hitting the graph."""
    resp = client.post(
        "/plan",
        json={"thread_id": "t", "message": "x" * 20_001},
    )
    assert resp.status_code == 400


def test_plan_stream_message_too_long_rejected(client):
    """/plan/stream rejects oversized message."""
    resp = client.post(
        "/plan/stream",
        json={"thread_id": "t", "message": "x" * 20_001},
    )
    assert resp.status_code == 400


def test_chat_stream_message_too_long_rejected(client):
    """/chat/stream rejects oversized message."""
    resp = client.post(
        "/chat/stream",
        json={"thread_id": "t", "message": "x" * 20_001},
    )
    assert resp.status_code == 400


# --- S7: export size cap ---

def test_export_section_too_long_rejected(client):
    """PDF export rejects oversized section with 400."""
    resp = client.post(
        "/plan/export",
        json={
            "plan": "p" * 100_001,
            "cost": "c",
            "edges": "e",
            "prd": "r",
            "idea": "i",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "export section too long"


def test_export_total_too_large_rejected(client):
    """PDF export rejects oversized total payload with 400."""
    # 4 sections at max (100k) + idea pushes total past 400k without
    # tripping the per-section cap first.
    full = "x" * 100_000
    resp = client.post(
        "/plan/export",
        json={
            "plan": full,
            "cost": full,
            "edges": full,
            "prd": full,
            "idea": "i",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "export payload too large"


# --- S4: error hygiene ---

def test_plan_500_never_leaks_exception(client, monkeypatch):
    """Graph crash → generic 500, no str(e) in response body."""
    def _boom(*a, **k):
        raise RuntimeError("SECRET-DB-PASSWORD-LEAK")

    monkeypatch.setattr("api.main.graph", Mock(invoke=_boom))
    resp = client.post("/plan", json={"thread_id": "t", "message": "plan it"})
    assert resp.status_code == 500
    body = resp.text
    assert "SECRET-DB-PASSWORD-LEAK" not in body
    assert "Traceback" not in body
    assert resp.json()["detail"] == "Internal server error"


def test_chat_500_never_leaks_exception(client, monkeypatch):
    """Chat graph crash → generic 500, no str(e) in response body."""
    def _boom(*a, **k):
        raise RuntimeError("SECRET-DB-PASSWORD-LEAK")

    monkeypatch.setattr("api.main.graph", Mock(invoke=_boom))
    monkeypatch.setattr("api.main.load_memories", lambda *a, **k: "")
    resp = client.post("/chat", json={"thread_id": "t", "message": "hi"})
    assert resp.status_code == 500
    assert "SECRET-DB-PASSWORD-LEAK" not in resp.text
    assert resp.json()["detail"] == "Internal server error"


def test_export_500_never_leaks_exception(client, monkeypatch):
    """PDF export crash → generic 500, no str(e) in response body."""
    def _boom(*a, **k):
        raise RuntimeError("SECRET-DB-PASSWORD-LEAK")

    monkeypatch.setattr(
        "api.main.generate_pdf", _boom
    )
    resp = client.post(
        "/plan/export",
        json={"plan": "a", "cost": "b", "edges": "c", "prd": "d", "idea": "e"},
    )
    assert resp.status_code == 500
    assert "SECRET-DB-PASSWORD-LEAK" not in resp.text
    assert resp.json()["detail"] == "Internal server error"


def test_no_bare_except_pass_in_src():
    """src/ must not contain silent except:pass / except Exception: pass."""
    import pathlib
    import re

    src = pathlib.Path(__file__).resolve().parents[2] / "src"
    pattern = re.compile(
        r"except\s+(?:Exception\s+)?(?:as\s+\w+\s*)?:\s*(?:#\s*)?(?:pass|continue)\b",
        re.MULTILINE,
    )
    offenders = []
    for py in src.rglob("*.py"):
        if "__pycache__" in str(py):
            continue
        text = py.read_text(encoding="utf-8")
        if pattern.search(text):
            offenders.append(str(py.relative_to(src)))
    assert not offenders, f"silent except found: {offenders}"


# --- Layer 1: agents scorecard + timing on /plan ---

def test_plan_returns_agents_scorecard(client, monkeypatch):
    """/plan response includes agents success + latency_ms and timing block."""
    _mock_pipeline(monkeypatch)
    resp = client.post("/plan", json={"thread_id": "t", "message": "plan it"})
    assert resp.status_code == 200
    body = resp.json()
    assert "agents" in body
    for name in ("planner", "cost", "edge_case", "doc"):
        assert name in body["agents"]
        assert body["agents"][name]["success"] is True
        assert body["agents"][name]["latency_ms"] is not None
    assert "timing" in body
    timing = body["timing"]
    assert timing["total_ms"] >= 0
    assert timing["parallel_ms"] >= 0
    assert timing["sequential_est_ms"] >= 0
