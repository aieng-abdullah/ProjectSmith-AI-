import agents.node.chat_node as chat_node
import agents.node.cost as cost_node
import agents.node.doc_node as doc_node
import agents.node.edge_case as edge_case_node
import agents.node.planner as planner_node
import agents.sub_agents.memory_agent as memory_agent_module

from agents.sub_agents.chat_agent import ChatAgent
from agents.sub_agents.cost_agent import CostAgent
from agents.sub_agents.doc_agent import DocAgent
from agents.sub_agents.edge_case_agent import EdgeCaseAgent
from agents.sub_agents.memory_agent import MemoryAgent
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
    monkeypatch.setattr(
        memory_agent_module, "summarize_and_save", lambda user_id, thread_id: None
    )

    planner_result = PlannerAgent().run("idea", "context")
    cost_result = CostAgent().run("idea", "plan text")
    edge_result = EdgeCaseAgent().run("idea", "plan text")
    doc_result = DocAgent().run(
        "idea",
        {"plan": "plan text", "cost": "cost text", "edges": "edges text"},
    )
    chat_result = ChatAgent().run("idea", "ltm-context")
    memory_result = MemoryAgent().run("idea", "USER_ID:test\nTHREAD_ID:thread123")

    assert planner_result["success"] is True
    assert planner_result["agent_name"] == "planner"
    assert cost_result["success"] is True
    assert edge_result["success"] is True
    assert doc_result["success"] is True
    assert chat_result["success"] is True
    assert chat_result["output"] == "chat-output"
    assert memory_result["success"] is True
    assert "thread123" in memory_result["output"]


def test_doc_agent_rejects_non_dict_context():
    result = DocAgent().run("idea", "PLAN: only first line")
    assert result["success"] is False
    assert result["output"] == ""


def test_planner_retry_on_missing_headers(monkeypatch):
    calls = {"n": 0}
    bad = "no headers here"
    good = VALID_PLAN

    def fake_generate(*args, **kwargs):
        calls["n"] += 1
        return iter([bad if calls["n"] == 1 else good])

    monkeypatch.setattr(planner_node._service, "generate", fake_generate)
    result = PlannerAgent().run("idea", "context")
    assert calls["n"] == 2  # one retry
    assert result["success"] is True


def test_planner_fails_after_retry_still_bad(monkeypatch):
    monkeypatch.setattr(
        planner_node._service, "generate", lambda *a, **k: iter(["still bad"])
    )
    result = PlannerAgent().run("idea", "context")
    assert result["success"] is False
    assert result["error"] is not None
