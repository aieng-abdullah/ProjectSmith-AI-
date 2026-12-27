"""EdgeCaseAgent — runs edge_case_node against plan context."""

# agents/sub_agents/edge_case_agent.py
from agents.node.edge_case import edge_case_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class EdgeCaseAgent(BaseSubAgent):
    """Wraps edge_case_node; success = non-empty, error-marker-free edges output."""

    name = "edge_case"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build plan-mode AgentState and run edge-case node."""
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
        ok = bool(output.strip()) and "[Error:" not in output
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=ok,
            error=None if ok else "empty or error edge_case output",
            latency_ms=None,
            attempts=1,
        )
