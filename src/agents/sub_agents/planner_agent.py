"""PlannerAgent — runs planner_node to produce the phased project plan."""

# agents/sub_agents/planner_agent.py
from agents.node.planner import planner_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult
from llms.validate import build_retry_note, validate_headers

REQUIRED_HEADERS = ["## Assumptions", "## Phases", "## Scope", "## First 5 steps"]


class PlannerAgent(BaseSubAgent):
    """Wraps planner_node; validates required headers with one retry."""

    name = "planner"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState, run planner, gate on headers."""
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

        ok, missing = validate_headers(output, REQUIRED_HEADERS)
        if not ok:
            state["retry_note"] = build_retry_note(missing)
            result = planner_node(state)
            output = result.get("plan", "")
            ok, missing = validate_headers(output, REQUIRED_HEADERS)

        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=ok,
            error=None if ok else f"missing headers: {', '.join(missing)}",
        )
