"""Per-prompt-type token usage registry — eval/telemetry read via snapshot()."""

import logging
from threading import Lock

from langchain_core.callbacks import BaseCallbackHandler

logger = logging.getLogger(__name__)

_lock = Lock()
_usage: dict[str, dict[str, int]] = {}

_COUNTER_KEYS = ("prompt_tokens", "completion_tokens", "total_tokens")


def record(prompt_type: str, token_usage: dict | None) -> None:
    """Accumulate one call's token usage under prompt_type. Never raises."""
    if not token_usage or not isinstance(token_usage, dict):
        return
    try:
        with _lock:
            cur = _usage.setdefault(prompt_type, {k: 0 for k in (*_COUNTER_KEYS, "reasoning_tokens")})
            for key in _COUNTER_KEYS:
                val = token_usage.get(key)
                if isinstance(val, (int, float)):
                    cur[key] += int(val)
            details = token_usage.get("completion_tokens_details") or {}
            reasoning = details.get("reasoning_tokens")
            if isinstance(reasoning, (int, float)):
                cur["reasoning_tokens"] += int(reasoning)
    except Exception:
        logger.exception("usage record failed for %s", prompt_type)


def snapshot() -> dict[str, dict[str, int]]:
    """Return a copy of accumulated usage keyed by prompt_type."""
    with _lock:
        return {k: dict(v) for k, v in _usage.items()}


def reset() -> None:
    """Clear all accumulated usage (eval runs reset per scenario)."""
    with _lock:
        _usage.clear()


class UsageRecorder(BaseCallbackHandler):
    """LangChain callback: funnels on_llm_end token_usage into the registry."""

    def __init__(self, prompt_type: str):
        """Bind recorder to one prompt_type (unique per pipeline stage)."""
        super().__init__()
        self.prompt_type = prompt_type

    def on_llm_end(self, response, **kwargs) -> None:  # noqa: ANN001, ANN003 - LangChain callback contract
        """Extract token usage from LLMResult; streams lack llm_output — fall back."""
        record(self.prompt_type, _extract_token_usage(response))


def _extract_token_usage(response) -> dict | None:  # noqa: ANN001 - LangChain LLMResult
    """Pull token usage from llm_output, message.response_metadata, or usage_metadata."""
    llm_output = getattr(response, "llm_output", None) or {}
    token_usage = llm_output.get("token_usage")
    if token_usage:
        return token_usage
    for generations in getattr(response, "generations", None) or []:
        for generation in generations:
            message = getattr(generation, "message", None)
            if message is None:
                continue
            meta = getattr(message, "response_metadata", None) or {}
            token_usage = meta.get("token_usage")
            if token_usage:
                return token_usage
            usage = getattr(message, "usage_metadata", None)
            if usage and usage.get("total_tokens"):
                return {
                    "prompt_tokens": usage.get("input_tokens", 0),
                    "completion_tokens": usage.get("output_tokens", 0),
                    "total_tokens": usage.get("total_tokens", 0),
                }
    return None
