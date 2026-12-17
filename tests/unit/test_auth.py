"""Unit tests for the JWT auth dependency (HS256 path)."""

from types import SimpleNamespace

import jwt
import pytest
from fastapi import HTTPException, Request

from api.auth import get_claims, require_user

SECRET = "test-jwt-secret-0123456789abcdef0123456789"


def _make_request(token: str | None = None) -> Request:
    """Build a bare ASGI Request with an optional Bearer token."""
    headers = []
    if token is not None:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("test", 80),
    }
    return Request(scope)


@pytest.fixture
def hs256_settings(monkeypatch):
    """Point api.auth.settings at an HS256-only test config."""
    fake = SimpleNamespace(
        SUPABASE_JWT_SECRET=SECRET,
        SUPABASE_URL="",
    )
    monkeypatch.setattr("api.auth.settings", fake)
    return fake


def _encode(payload: dict) -> str:
    """Encode a JWT with the test secret."""
    return jwt.encode(payload, SECRET, algorithm="HS256")


def test_missing_header_rejects(hs256_settings):
    """No Authorization header → 401 Not authenticated."""
    with pytest.raises(HTTPException) as exc:
        get_claims(_make_request(None))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Not authenticated"


def test_malformed_header_rejects(hs256_settings):
    """Authorization without Bearer prefix → 401."""
    request = _make_request(None)
    request.scope["headers"] = [(b"authorization", b"Token abc")]
    with pytest.raises(HTTPException) as exc:
        get_claims(request)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Not authenticated"


def test_garbage_token_rejects(hs256_settings):
    """Unparseable token → 401 Invalid token."""
    with pytest.raises(HTTPException) as exc:
        get_claims(_make_request("not-a-jwt"))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid token"


def test_expired_token_rejects(hs256_settings):
    """Expired token → 401 Token expired."""
    token = _encode({"sub": "u1", "exp": 1})
    with pytest.raises(HTTPException) as exc:
        get_claims(_make_request(token))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Token expired"


def test_valid_token_returns_claims(hs256_settings):
    """Valid HS256 token → claims dict with sub."""
    token = _encode({"sub": "u1", "role": "authenticated"})
    claims = get_claims(_make_request(token))
    assert claims["sub"] == "u1"
    assert claims["role"] == "authenticated"


def test_require_user_returns_sub(hs256_settings):
    """require_user returns the sub claim."""
    assert require_user({"sub": "u1"}) == "u1"


def test_require_user_missing_sub_rejects(hs256_settings):
    """require_user without sub → 401."""
    with pytest.raises(HTTPException) as exc:
        require_user({"role": "authenticated"})
    assert exc.value.status_code == 401
