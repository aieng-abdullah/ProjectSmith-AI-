"""Brave Search API helpers for pricing and competitor context."""

import logging

import httpx

from llms.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 8
_MAX_RESULTS = 2
_MAX_QUERY_LEN = 120


def build_query(idea: str, suffix: str, max_len: int = _MAX_QUERY_LEN) -> str:
    """Build short search query from idea title; never pass full transcript."""
    if not idea:
        return suffix
    # first non-empty line, strip markdown noise
    title = ""
    for line in idea.splitlines():
        cleaned = line.strip().lstrip("#").strip().lstrip("*").strip()
        if cleaned:
            title = cleaned
            break
    if not title:
        return suffix
    # truncate at word boundary
    if len(title) > max_len:
        cut = title[:max_len]
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        title = cut.rstrip()
    return f"{title} {suffix}".strip()


def _not_configured() -> dict:
    """Return uniform failure when BRAVE_API_KEY missing."""
    return {"ok": False, "reason": "not_configured"}


def brave_search(query: str) -> dict:
    """Call Brave Web Search; return uniform {ok, results|reason} dict."""
    api_key = settings.BRAVE_API_KEY
    if not api_key:
        logger.warning("BRAVE_API_KEY not set; search skipped")
        return _not_configured()

    try:
        resp = httpx.get(
            settings.BRAVE_API_URL,
            headers={
                "X-Subscription-Token": api_key,
                "Accept": "application/json",
            },
            params={"q": query, "count": _MAX_RESULTS},
            timeout=_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        data = resp.json()
    except httpx.TimeoutException:
        logger.warning("Brave search timeout")
        return {"ok": False, "reason": "timeout"}
    except httpx.HTTPStatusError as e:
        logger.warning("Brave search HTTP %s", e.response.status_code)
        return {"ok": False, "reason": "http_error"}
    except Exception:
        logger.exception("Brave search failed")
        return {"ok": False, "reason": "parse_error"}

    raw = data.get("web", {}).get("results", []) or []
    results = [
        {
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "snippet": item.get("description", ""),
        }
        for item in raw[:_MAX_RESULTS]
    ]
    return {"ok": True, "results": results}


def format_search(result: dict) -> str:
    """Format search result dict into prompt-friendly text."""
    if not result.get("ok"):
        return "no search results available — use estimates only"
    results = result.get("results", [])
    if not results:
        return "no search results available — use estimates only"
    lines = []
    for r in results:
        lines.append(f"- {r.get('title', '')}: {r.get('snippet', '')}")
    return "\n".join(lines)


def search_pricing(idea: str) -> dict:
    """Search pricing for an idea; returns uniform Brave result dict."""
    query = build_query(idea, "cost 2026")
    return brave_search(query)


def search_competitors(idea: str) -> dict:
    """Search competitors for an idea; returns uniform Brave result dict."""
    query = build_query(idea, "competitors alternatives")
    return brave_search(query)
