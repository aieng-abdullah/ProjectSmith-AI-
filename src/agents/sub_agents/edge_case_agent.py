"""EdgeCaseAgent — runs edge_case_node against plan and cost context."""

# agents/sub_agents/edge_case_agent.py
from agents.node.edge_case import edge_case_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class EdgeCaseAgent(BaseSubAgent):
    """Wraps edge_case_node; context is the planner's full plan (cost runs parallel, empty)."""

    name = "edge_case"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState with plan=context, cost empty; return risks."""
        state = AgentState(
            messages=[],
            user_input=idea,
            ready_to_plan=True,
            plan=context,
            cost="",
            edges="",
            prd="",
        )
        result = edge_case_node(state)
        output = result.get("edges", "")
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=bool(output),
            error=None
        )
