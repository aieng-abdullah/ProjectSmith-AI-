"""CostAgent — runs cost_node with the planner's plan as context."""

# agents/sub_agents/cost_agent.py
from agents.node.cost import cost_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class CostAgent(BaseSubAgent):
    """Wraps cost_node; context is the planner's full plan to price out."""

    name = "cost"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState (plan=context) and return cost output."""
        state = AgentState(
            messages=[],
            user_input=idea,
            ready_to_plan=True,
            plan=context,
            cost="",
            edges="",
            prd="",
        )
        result = cost_node(state)
        output = result.get("cost", "")
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=bool(output),
            error=None
        )
