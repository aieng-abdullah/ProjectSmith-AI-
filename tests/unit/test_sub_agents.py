import agents.node.chat_node as chat_node
import agents.node.cost as cost_node
import agents.node.doc_node as doc_node
import agents.node.edge_case as edge_case_node
import agents.node.planner as planner_node

from agents.sub_agents.chat_agent import ChatAgent
from agents.sub_agents.cost_agent import CostAgent
from agents.sub_agents.doc_agent import DocAgent
from agents.sub_agents.edge_case_agent import EdgeCaseAgent
from agents.sub_agents.planner_agent import PlannerAgent

VALID_PLAN = (
    "## Assumptions\nstmt | risk | validation\n"
    "## Phases\nphase stuff\n"
    "## Scope\nin/out\n"
    "## First 5 steps\n1. do x\n"
)
VALID_COST = (
    "## One-time\n$0 [estimate]\n"
    "## Monthly\n$10 [estimate]\n"
    "## Free-tier path\nfree stuff\n"
    "## Total (3 months)\n$0 + $30 = $30\n"
)
VALID_EDGES = "\n".join(
    f"**Risk {i} — n**\n- **Severity:** High\n- **Likelihood:** Low\n"
    f"- **What & impact:** a\n- **Mitigation:** b\n- **Trigger signal:** c\n"
    for i in range(1, 7)
)
VALID_PRD = "\n".join(
    f"## {s}\ncontent"
    for s in [
        "Summary",
        "Problem",
        "Assumptions",
        "Requirements",
        "Phases",
        "Cost",
        "Risks",
        "Non-goals",
        "Open questions",
    ]
)


def test_sub_agents_run_standalone(monkeypatch):
    monkeypatch.setattr(
        planner_node._service,
        "generate",
        lambda *args, **kwargs: iter([VALID_PLAN]),
    )
    monkeypatch.setattr(
        cost_node.llm, "generate", lambda *args, **kwargs: iter([VALID_COST])
    )
    monkeypatch.setattr(
        "agents.tools.web_search.search_pricing",
        lambda query: {"ok": True, "results": [{"title": "T", "url": "u", "snippet": "S"}]},
    )
    monkeypatch.setattr(
        "agents.tools.web_search.search_competitors",
        lambda query: {"ok": True, "results": []},
    )
    monkeypatch.setattr(
        edge_case_node.llm, "generate", lambda *args, **kwargs: iter([VALID_EDGES])
    )
    monkeypatch.setattr(
        doc_node.llm, "generate", lambda *args, **kwargs: iter([VALID_PRD])
    )
    monkeypatch.setattr(
        chat_node.llm, "generate", lambda *args, **kwargs: iter(["chat-output"])
    )

    planner_result = PlannerAgent().run("idea", "context")
    cost_result = CostAgent().run("idea", "plan text")
    edge_result = EdgeCaseAgent().run("idea", "plan text")
    doc_result = DocAgent().run(
        "idea",
        {"plan": "plan text", "cost": "cost text", "edges": "edges text"},
    )
    chat_result = ChatAgent().run("idea", "ltm-context")

    assert planner_result["success"] is True
    assert planner_result["agent_name"] == "planner"
    assert cost_result["success"] is True
    assert edge_result["success"] is True
    assert doc_result["success"] is True
    assert chat_result["success"] is True
    assert chat_result["output"] == "chat-output"


def test_doc_agent_rejects_non_dict_context():
    result = DocAgent().run("idea", "PLAN: only first line")
    assert result["success"] is False
    assert result["output"] == ""


def test_doc_agent_partial_context_still_succeeds(monkeypatch):
    """Cost/edge empty (upstream failure) — doc must still assemble PRD."""
    monkeypatch.setattr(
        doc_node.llm, "generate", lambda *args, **kwargs: iter([VALID_PRD])
    )
    result = DocAgent().run(
        "idea",
        {"plan": VALID_PLAN, "cost": "", "edges": ""},
    )
    assert result["success"] is True
    assert result["output"] == VALID_PRD


def test_planner_empty_output_fails(monkeypatch):
    monkeypatch.setattr(
        planner_node._service, "generate", lambda *a, **k: iter([""])
    )
    result = PlannerAgent().run("idea", "context")
    assert result["success"] is False
    assert result["error"] is not None


def test_sub_agents_fail_on_error_marker(monkeypatch):
    """LLMService [Error: ...] marker is non-empty but not a real output."""
    marker = "\n[Error: Model response interrupted.]"
    monkeypatch.setattr(
        "agents.sub_agents.planner_agent.planner_node",
        lambda state: {"plan": marker},
    )
    monkeypatch.setattr(
        "agents.sub_agents.cost_agent.cost_node",
        lambda state: {"cost": marker},
    )
    monkeypatch.setattr(
        "agents.sub_agents.edge_case_agent.edge_case_node",
        lambda state: {"edges": marker},
    )
    monkeypatch.setattr(
        "agents.sub_agents.doc_agent.doc_node",
        lambda state: {"prd": marker},
    )

    results = [
        PlannerAgent().run("idea", "context"),
        CostAgent().run("idea", "plan text"),
        EdgeCaseAgent().run("idea", "plan text"),
        DocAgent().run("idea", {"plan": "p", "cost": "c", "edges": "e"}),
    ]
    for result in results:
        assert result["success"] is False, result["agent_name"]
        assert result["error"] is not None, result["agent_name"]
