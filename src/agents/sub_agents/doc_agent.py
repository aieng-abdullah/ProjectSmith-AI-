"""DocAgent — runs doc_node to assemble the final PRD from pipeline results."""

# agents/sub_agents/doc_agent.py
from agents.node.doc_node import doc_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class DocAgent(BaseSubAgent):
    """Wraps doc_node; accepts structured plan/cost/edges dict as context."""

    name = "doc"

    def run(self, idea: str, context: dict) -> SubAgentResult:
        """Build AgentState from structured context, run doc_node, return PRD."""
        if not isinstance(context, dict):
            return SubAgentResult(
                agent_name=self.name,
                output="",
                success=False,
                error="DocAgent context must be a dict with plan/cost/edges",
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
        )
        result = doc_node(state)
        output = result.get("prd", "")
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=bool(output),
            error=None
        )
