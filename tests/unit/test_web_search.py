"""Unit tests for Tavily Search helpers."""

from unittest.mock import patch

from agents.tools.web_search import (
    build_query,
    format_search,
    search_competitors,
    search_pricing,
    tavily_search,
)


def test_build_query_truncates_long_title():
    idea = "a" * 200
    query = build_query(idea, "cost 2026")
    assert len(query) <= 130  # 120 + space + suffix
    assert query.endswith("cost 2026")


def test_build_query_uses_first_line_not_transcript():
    idea = "My SaaS Idea\nUser: more chat\nAssistant: reply"
    query = build_query(idea, "cost 2026")
    assert query.startswith("My SaaS Idea")
    assert "Assistant" not in query


def test_build_query_word_boundary():
    idea = "alpha beta gamma delta epsilon " * 10
    query = build_query(idea, "cost 2026")
    title_part = query.replace(" cost 2026", "")
    last_word = title_part.split()[-1]
    # last word must be one of the original complete words
    assert last_word in {"alpha", "beta", "gamma", "delta", "epsilon"}


def test_build_query_empty_idea():
    assert build_query("", "cost 2026") == "cost 2026"


def test_tavily_search_keyless_header_when_no_key(monkeypatch):
    monkeypatch.setattr(
        "agents.tools.web_search.settings",
        type("S", (), {"TAVILY_API_KEY": "", "TAVILY_API_URL": "https://example.com"})(),
    )
    captured = {}

    class FakeResp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"results": []}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["headers"] = headers
        return FakeResp()

    with patch("agents.tools.web_search.httpx.post", side_effect=fake_post):
        result = tavily_search("q")

    assert result == {"ok": True, "results": []}
    assert captured["headers"]["X-Tavily-Access-Mode"] == "keyless"
    assert "Authorization" not in captured["headers"]


def test_tavily_search_bearer_when_key_set(monkeypatch):
    monkeypatch.setattr(
        "agents.tools.web_search.settings",
        type("S", (), {"TAVILY_API_KEY": "tvly-test", "TAVILY_API_URL": "https://example.com"})(),
    )
    captured = {}

    class FakeResp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"results": []}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["headers"] = headers
        return FakeResp()

    with patch("agents.tools.web_search.httpx.post", side_effect=fake_post):
        result = tavily_search("q")

    assert result["ok"] is True
    assert captured["headers"]["Authorization"] == "Bearer tvly-test"
    assert "X-Tavily-Access-Mode" not in captured["headers"]


def test_tavily_search_success(monkeypatch):
    monkeypatch.setattr(
        "agents.tools.web_search.settings",
        type("S", (), {"TAVILY_API_KEY": "tvly-test", "TAVILY_API_URL": "https://example.com"})(),
    )

    class FakeResp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "results": [
                    {"title": "T1", "url": "u1", "content": "s1"},
                    {"title": "T2", "url": "u2", "content": "s2"},
                    {"title": "T3", "url": "u3", "content": "s3"},
                ]
            }

    with patch("agents.tools.web_search.httpx.post", return_value=FakeResp()):
        result = tavily_search("q")

    assert result["ok"] is True
    assert len(result["results"]) == 2  # max 2
    assert result["results"][0]["title"] == "T1"
    assert result["results"][0]["snippet"] == "s1"


def test_tavily_search_timeout(monkeypatch):
    import httpx

    monkeypatch.setattr(
        "agents.tools.web_search.settings",
        type("S", (), {"TAVILY_API_KEY": "tvly-test", "TAVILY_API_URL": "https://example.com"})(),
    )
    with patch(
        "agents.tools.web_search.httpx.post",
        side_effect=httpx.TimeoutException("slow"),
    ):
        result = tavily_search("q")
    assert result == {"ok": False, "reason": "timeout"}


def test_tavily_search_http_error(monkeypatch):
    import httpx

    monkeypatch.setattr(
        "agents.tools.web_search.settings",
        type("S", (), {"TAVILY_API_KEY": "tvly-test", "TAVILY_API_URL": "https://example.com"})(),
    )

    class FakeResp:
        status_code = 429

        def raise_for_status(self):
            raise httpx.HTTPStatusError("rate limited", request=None, response=self)

    with patch("agents.tools.web_search.httpx.post", return_value=FakeResp()):
        result = tavily_search("q")
    assert result == {"ok": False, "reason": "http_error"}


def test_tavily_search_bad_json_returns_parse_error(monkeypatch):
    monkeypatch.setattr(
        "agents.tools.web_search.settings",
        type("S", (), {"TAVILY_API_KEY": "tvly-test", "TAVILY_API_URL": "https://example.com"})(),
    )

    class FakeResp:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            raise ValueError("not json")

    with patch("agents.tools.web_search.httpx.post", return_value=FakeResp()):
        result = tavily_search("q")
    assert result == {"ok": False, "reason": "parse_error"}


def test_search_pricing_query_shape(monkeypatch):
    captured = {}

    def fake_tavily(query):
        captured["query"] = query
        return {"ok": True, "results": []}

    monkeypatch.setattr("agents.tools.web_search.tavily_search", fake_tavily)
    search_pricing("My Cool App")
    assert "cost 2026" in captured["query"]
    assert "My Cool App" in captured["query"]


def test_search_competitors_query_shape(monkeypatch):
    captured = {}

    def fake_tavily(query):
        captured["query"] = query
        return {"ok": True, "results": []}

    monkeypatch.setattr("agents.tools.web_search.tavily_search", fake_tavily)
    search_competitors("My Cool App")
    assert "competitors alternatives" in captured["query"]


def test_format_search_ok():
    result = {"ok": True, "results": [{"title": "T", "url": "u", "snippet": "S"}]}
    text = format_search(result)
    assert "T" in text
    assert "S" in text


def test_format_search_not_ok():
    text = format_search({"ok": False, "reason": "not_configured"})
    assert "estimates only" in text


def test_format_search_empty_results():
    text = format_search({"ok": True, "results": []})
    assert "estimates only" in text
