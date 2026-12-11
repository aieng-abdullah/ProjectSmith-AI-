"""DuckDuckGo web-search helpers for pricing and competitor context."""

import logging

from langchain_community.tools import DuckDuckGoSearchRun

logger = logging.getLogger(__name__)

search = DuckDuckGoSearchRun()


def web_search(query: str) -> str:
    """Run a free-text search; return "" on failure (never raises)."""
    try:
        result = search.run(query)
        return result
    except Exception as e:
        logger.error(f"Search failed: {e}")
        return ""


def search_pricing(idea: str) -> str:
    """Search free build-tool pricing for an idea; capped at 1000 chars."""
    try:
        result = search.run(f"best free tools to build {idea} startup 2025")
        return result[:1000]  # keep it short
    except Exception as e:
        logger.error(f"Pricing search failed: {e}")
        return ""


def search_competitors(idea: str) -> str:
    """Search existing competitors for an idea; capped at 1000 chars."""
    try:
        result = search.run(f"existing apps similar to {idea} startup competitors")
        return result[:1000]
    except Exception as e:
        logger.error(f"Competitor search failed: {e}")
        return ""
