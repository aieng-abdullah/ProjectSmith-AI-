"""CostAgent — runs cost_node with the planner's plan as context."""

# agents/sub_agents/cost_agent.py
from agents.node.cost import cost_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class CostAgent(BaseSubAgent):
    """Wraps cost_node; success = non-empty cost output."""

    name = "cost"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState (plan=context) and run cost node."""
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
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=bool(output.strip()),
            error=None if output.strip() else "empty cost output",
            latency_ms=None,
        )
