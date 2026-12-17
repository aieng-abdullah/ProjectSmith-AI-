"""DocAgent — runs doc_node to assemble the final PRD from pipeline results."""

# agents/sub_agents/doc_agent.py
from agents.node.doc_node import doc_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult
from llms.validate import build_retry_note, validate_headers

REQUIRED_HEADERS = [
    "## Summary",
    "## Problem",
    "## Assumptions",
    "## Requirements",
    "## Phases",
    "## Cost",
    "## Risks",
    "## Non-goals",
    "## Open questions",
]


class DocAgent(BaseSubAgent):
    """Wraps doc_node; accepts structured dict, validates 9-section PRD."""

    name = "doc"

    def run(self, idea: str, context: dict) -> SubAgentResult:
        """Build AgentState from structured context, gate on 9-section PRD."""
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
            retry_note="",
        )
        result = doc_node(state)
        output = result.get("prd", "")

        ok, missing = validate_headers(output, REQUIRED_HEADERS)
        if not ok:
            state["retry_note"] = build_retry_note(missing)
            result = doc_node(state)
            output = result.get("prd", "")
            ok, missing = validate_headers(output, REQUIRED_HEADERS)

        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=ok,
            error=None if ok else f"missing headers: {', '.join(missing)}",
        )
