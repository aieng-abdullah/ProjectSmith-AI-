"""DocAgent — runs doc_node to assemble the final PRD from pipeline results."""

# agents/sub_agents/doc_agent.py
from agents.node.doc_node import doc_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class DocAgent(BaseSubAgent):
    """Wraps doc_node; accepts structured dict context; success = clean PRD output."""

    name = "doc"

    def run(self, idea: str, context) -> SubAgentResult:
        """Build AgentState from structured context and run doc node."""
        if not isinstance(context, dict):
            return SubAgentResult(
                agent_name=self.name,
                output="",
                success=False,
                error="DocAgent context must be a dict with plan/cost/edges",
                latency_ms=None,
                attempts=1,
            )

        plan = context.get("plan", "")
        cost = context.get("cost", "")
        edges = context.get("edges", "")

        state = AgentState(
            messages=[],
            user_input=idea,
            ready_to_plan=True,
            plan=plan,
            cost=cost,
            edges=edges,
            prd="",
            retry_note="",
        )
        result = doc_node(state)
        output = result.get("prd", "")
        ok = bool(output.strip()) and "[Error:" not in output
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=ok,
            error=None if ok else "empty or error doc output",
            latency_ms=None,
            attempts=1,
        )
