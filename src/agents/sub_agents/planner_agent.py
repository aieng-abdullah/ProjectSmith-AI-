"""PlannerAgent — runs planner_node to produce the phased project plan."""

# agents/sub_agents/planner_agent.py
from agents.node.planner import planner_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class PlannerAgent(BaseSubAgent):
    """Wraps planner_node; success = non-empty, error-marker-free plan output."""

    name = "planner"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState and run planner."""
        state = AgentState(
            messages=[],
            user_input=idea,
            ready_to_plan=True,
            plan="",
            cost="",
            edges="",
            prd="",
            retry_note="",
        )
        result = planner_node(state)
        output = result.get("plan", "")
        # Error marker from LLMService is non-empty but not a real plan.
        ok = bool(output.strip()) and "[Error:" not in output
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=ok,
            error=None if ok else "empty or error planner output",
            latency_ms=None,
            attempts=1,
        )
