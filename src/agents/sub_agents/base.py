"""Base class for supervisor sub-agents with fault-tolerant execution."""

# agents/sub_agents/base.py
import logging
import time

from agents.supervisor_state import SubAgentResult

logger = logging.getLogger(__name__)

# one retry covers transient empty/error LLM output (lite-model long-prompt flakes)
_MAX_ATTEMPTS = 2


class BaseSubAgent:
    """Abstract sub-agent: subclasses implement run(); _safe_run wraps it."""

    name: str

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Execute the agent. Must be overridden by subclasses."""
        raise NotImplementedError

    def _safe_run(self, idea: str, context: str) -> SubAgentResult:
        """Run up to twice; retry once on failed result or exception.

        Never raises. Result carries attempts (1 = clean first pass) so eval
        can score first-attempt vs retried pass rates separately.
        """
        start = time.perf_counter()
        attempts = 0
        while attempts < _MAX_ATTEMPTS:
            attempts += 1
            try:
                logger.info(f"[{self.name}] start | idea={idea[:50]}... attempt={attempts}")
                result = self.run(idea, context)
                result["attempts"] = attempts
                if result.get("success"):
                    break
                if attempts < _MAX_ATTEMPTS:
                    logger.warning(
                        f"[{self.name}] attempt {attempts} failed "
                        f"({result.get('error') or 'no error'}) — retrying once"
                    )
                else:
                    logger.error(
                        f"[{self.name}] failed after {attempts} attempts | "
                        f"error={result.get('error')}"
                    )
            except Exception as e:
                if attempts >= _MAX_ATTEMPTS:
                    latency_ms = (time.perf_counter() - start) * 1000
                    logger.error(f"[{self.name}] failed | error={e!s} latency_ms={latency_ms:.2f}")
                    return SubAgentResult(
                        agent_name=self.name,
                        output="",
                        success=False,
                        error=str(e),
                        latency_ms=round(latency_ms, 2),
                        attempts=attempts,
                    )
                logger.warning(
                    f"[{self.name}] attempt {attempts} raised {e!s} — retrying once"
                )
        latency_ms = (time.perf_counter() - start) * 1000
        result["latency_ms"] = round(latency_ms, 2)
        logger.info(
            f"[{self.name}] done | success={result['success']} "
            f"attempts={attempts} latency_ms={result['latency_ms']}"
        )
        return result
