"""Base class for supervisor sub-agents with fault-tolerant execution."""

# agents/sub_agents/base.py
import logging
import time

from agents.supervisor_state import SubAgentResult

logger = logging.getLogger(__name__)


class BaseSubAgent:
    """Abstract sub-agent: subclasses implement run(); _safe_run wraps it."""

    name: str

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Execute the agent. Must be overridden by subclasses."""
        raise NotImplementedError

    def _safe_run(self, idea: str, context: str) -> SubAgentResult:
        """Run the agent, catching exceptions into a failed SubAgentResult."""
        start = time.perf_counter()
        try:
            logger.info(f"[{self.name}] start | idea={idea[:50]}...")
            result = self.run(idea, context)
            latency_ms = (time.perf_counter() - start) * 1000
            result["latency_ms"] = round(latency_ms, 2)
            logger.info(
                f"[{self.name}] done | success={result['success']} latency_ms={result['latency_ms']}"
            )
            return result
        except Exception as e:
            latency_ms = (time.perf_counter() - start) * 1000
            logger.error(f"[{self.name}] failed | error={e!s} latency_ms={latency_ms:.2f}")
            return SubAgentResult(
                agent_name=self.name,
                output="",
                success=False,
                error=str(e),
                latency_ms=round(latency_ms, 2),
            )
