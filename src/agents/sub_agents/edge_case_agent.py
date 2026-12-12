"""EdgeCaseAgent — runs edge_case_node against plan context."""

# agents/sub_agents/edge_case_agent.py
from agents.node.edge_case import edge_case_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult
from llms.validate import build_retry_note, validate_edge_risks


class EdgeCaseAgent(BaseSubAgent):
    """Wraps edge_case_node; validates min 6 risks with Severity/Mitigation/Trigger."""

    name = "edge_case"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState, run edge node, gate on risk contract."""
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
        result = edge_case_node(state)
        output = result.get("edges", "")

        ok, missing = validate_edge_risks(output)
        if not ok:
            state["retry_note"] = build_retry_note(missing)
            result = edge_case_node(state)
            output = result.get("edges", "")
            ok, missing = validate_edge_risks(output)

        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=ok,
            error=None if ok else f"missing: {', '.join(missing)}",
        )
