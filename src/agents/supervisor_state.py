"""SupervisorState TypedDict and SubAgentResult — supervisor graph contracts."""

# agents/supervisor_state.py
from typing import TypedDict


class SubAgentResult(TypedDict):
    """Uniform return shape every sub-agent wraps its output in.

    attempts counts _safe_run tries (1 = first attempt clean; 2 = one retry).
    """

    agent_name: str
    output: str
    success: bool
    error: str | None
    latency_ms: float | None
    attempts: int


class SupervisorState(TypedDict):
    """Supervisor graph state: idea, intent, and per-agent result slots.

    planner_output holds the full planner result for cost/edge fan-out.
    plan/cost/edges hold full agent outputs (no truncation) and feed DocAgent
    as a structured dict via run_doc.
    """

    messages: list
    idea: str
    context: str
    intent: str
    planner_output: str | None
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
