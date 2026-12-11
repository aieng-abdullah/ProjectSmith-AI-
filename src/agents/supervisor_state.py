"""SupervisorState TypedDict and SubAgentResult — supervisor graph contracts."""

# agents/supervisor_state.py
from typing import TypedDict


class SubAgentResult(TypedDict):
    """Uniform return shape every sub-agent wraps its output in."""

    agent_name: str
    output: str
    success: bool
    error: str | None


class SupervisorState(TypedDict):
    """Supervisor graph state: idea, intent, and per-agent result slots."""

    messages: list
    idea: str
    context: str
    intent: str
    plan: str | None
    cost: str | None
    edges: str | None
    prd: str | None

    # Sub-agent results
    planner_result: SubAgentResult | None
    cost_result: SubAgentResult | None
    edge_case_result: SubAgentResult | None
    doc_result: SubAgentResult | None
    chat_result: SubAgentResult | None
    memory_result: SubAgentResult | None
