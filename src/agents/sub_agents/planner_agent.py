"""PlannerAgent — runs planner_node to produce the phased project plan."""

# agents/sub_agents/planner_agent.py
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult
from agents.node.planner import planner_node
from agents.state import AgentState


class PlannerAgent(BaseSubAgent):
    """Wraps planner_node; context param unused (plan generated from idea)."""

    name = "planner"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState and return planner output."""
        state = AgentState(
            messages=[],
            user_input=idea,
            ready_to_plan=True,
            plan="",
            cost="",
            edges="",
            prd="",
            mode="plan"
        )
        result = planner_node(state)
        output = result.get("plan", "")
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=bool(output),
            error=None
        )
