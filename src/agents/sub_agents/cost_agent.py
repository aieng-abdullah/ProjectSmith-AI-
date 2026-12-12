"""CostAgent — runs cost_node with the planner's plan as context."""

# agents/sub_agents/cost_agent.py
from agents.node.cost import cost_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult
from llms.validate import build_retry_note, validate_headers

REQUIRED_HEADERS = ["## One-time", "## Monthly", "## Free-tier path", "## Total (3 months)"]


class CostAgent(BaseSubAgent):
    """Wraps cost_node; validates required headers with one retry."""

    name = "cost"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState (plan=context), gate on headers."""
        state = AgentState(
            messages=[],
            user_input=idea,
            ready_to_plan=True,
            plan=context,
            cost="",
            edges="",
            prd="",
            retry_note="",
        )
        result = cost_node(state)
        output = result.get("cost", "")

        ok, missing = validate_headers(output, REQUIRED_HEADERS)
        if not ok:
            state["retry_note"] = build_retry_note(missing)
            result = cost_node(state)
            output = result.get("cost", "")
            ok, missing = validate_headers(output, REQUIRED_HEADERS)

        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=ok,
            error=None if ok else f"missing headers: {', '.join(missing)}",
        )
