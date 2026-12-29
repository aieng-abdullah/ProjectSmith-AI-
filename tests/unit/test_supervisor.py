from unittest.mock import Mock

from langchain_core.messages import HumanMessage

from agents.supervisor.supervisor import (  # noqa: E501
    supervisor,
    PlannerAgent,
    CostAgent,
    EdgeCaseAgent,
    DocAgent,
)


def _fake_result(agent_name: str, output: str):
    return {
        "agent_name": agent_name,
        "output": output,
        "success": bool(output),
        "error": None,
    }


def test_all_three_agents_produce_results(monkeypatch):
    monkeypatch.setattr(
        PlannerAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("planner", "plan"),
    )
    monkeypatch.setattr(
        CostAgent, "_safe_run", lambda self, idea, context: _fake_result("cost", "cost")
    )
    monkeypatch.setattr(
        EdgeCaseAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("edge_case", "edges"),
    )
    monkeypatch.setattr(
        DocAgent, "_safe_run", lambda self, idea, context: _fake_result("doc", "prd")
    )

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "some context",
    }

    result = supervisor.invoke(state, config={"configurable": {"thread_id": "test"}})

    assert result["planner_result"]["success"] is True
    assert result["cost_result"]["success"] is True
    assert result["edge_case_result"]["success"] is True
    assert result["doc_result"]["success"] is True
    assert result["plan"] == "plan"
    assert result["cost"] == "cost"
    assert result["edges"] == "edges"
    assert result["prd"] == "prd"


def test_cost_failure_still_produces_prd(monkeypatch):
    monkeypatch.setattr(
        PlannerAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("planner", "plan"),
    )
    monkeypatch.setattr(
        EdgeCaseAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("edge_case", "edges"),
    )
    monkeypatch.setattr(
        CostAgent,
        "_safe_run",
        lambda self, idea, context: {
            "agent_name": "cost",
            "output": "",
            "success": False,
            "error": "boom",
        },
    )
    monkeypatch.setattr(
        DocAgent, "_safe_run", lambda self, idea, context: _fake_result("doc", "prd")
    )

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "some context",
    }

    result = supervisor.invoke(state, config={"configurable": {"thread_id": "test"}})

    assert result["cost_result"]["success"] is False
    assert result["doc_result"]["success"] is True
    assert result["prd"] == "prd"


def test_edge_failure_still_produces_prd(monkeypatch):
    monkeypatch.setattr(
        PlannerAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("planner", "plan"),
    )
    monkeypatch.setattr(
        CostAgent, "_safe_run", lambda self, idea, context: _fake_result("cost", "cost")
    )
    monkeypatch.setattr(
        EdgeCaseAgent,
        "_safe_run",
        lambda self, idea, context: {
            "agent_name": "edge_case",
            "output": "",
            "success": False,
            "error": "boom",
        },
    )
    monkeypatch.setattr(
        DocAgent, "_safe_run", lambda self, idea, context: _fake_result("doc", "prd")
    )

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "some context",
    }

    result = supervisor.invoke(state, config={"configurable": {"thread_id": "test-edge-fail"}})

    assert result["edge_case_result"]["success"] is False
    assert result["doc_result"]["success"] is True
    assert result["prd"] == "prd"


def test_all_subagents_fail_doc_still_produces_prd(monkeypatch):
    """Worst case: planner + cost + edge all fail; real DocAgent still emits a PRD."""
    def _fail(self, idea, context):
        return {
            "agent_name": self.name,
            "output": "",
            "success": False,
            "error": "boom",
        }

    monkeypatch.setattr(PlannerAgent, "_safe_run", _fail)
    monkeypatch.setattr(CostAgent, "_safe_run", _fail)
    monkeypatch.setattr(EdgeCaseAgent, "_safe_run", _fail)
    monkeypatch.setattr(
        "agents.sub_agents.doc_agent.doc_node",
        lambda state: {"prd": "RECOVERED PRD"},
    )

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "some context",
    }

    result = supervisor.invoke(state, config={"configurable": {"thread_id": "test-all-fail"}})

    assert result["planner_result"]["success"] is False
    assert result["cost_result"]["success"] is False
    assert result["edge_case_result"]["success"] is False
    assert result["doc_result"]["success"] is True
    assert result["prd"] == "RECOVERED PRD"


def test_run_doc_receives_structured_context(monkeypatch):
    captured = {}

    def _capture_doc(self, idea, context):
        captured["context"] = context
        return _fake_result("doc", "prd")

    monkeypatch.setattr(
        PlannerAgent, "_safe_run", lambda self, idea, context: _fake_result("planner", "plan")
    )
    monkeypatch.setattr(
        CostAgent, "_safe_run", lambda self, idea, context: _fake_result("cost", "cost")
    )
    monkeypatch.setattr(
        EdgeCaseAgent,
        "_safe_run",
        lambda self, idea, context: _fake_result("edge_case", "edges"),
    )
    monkeypatch.setattr(DocAgent, "_safe_run", _capture_doc)

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "some context",
    }

    supervisor.invoke(state, config={"configurable": {"thread_id": "test"}})

    assert captured["context"] == {
        "plan": "plan",
        "cost": "cost",
        "edges": "edges",
    }


def test_chat_receives_ltm_from_config_not_user_message(monkeypatch):
    from agents.sub_agents.chat_agent import ChatAgent
    from agents.supervisor.supervisor import run_chat

    captured = {}

    def _capture_chat(self, idea, context):
        captured["idea"] = idea
        captured["context"] = context
        return _fake_result("chat", "hello")

    monkeypatch.setattr(ChatAgent, "_safe_run", _capture_chat)

    state = {
        "messages": [HumanMessage(content="hi")],
        "idea": "user message here",
        "context": "user message here",
    }
    config = {"configurable": {"ltm_context": "real ltm memories"}}

    run_chat(state, config)

    assert captured["context"] == "real ltm memories"
    assert captured["idea"] == "user message here"


def test_cost_receives_planner_output_not_raw_context(monkeypatch):
    captured = {}

    def _capture_planner(self, idea, context):
        return _fake_result("planner", "FULL PLAN TEXT")

    def _capture_cost(self, idea, context):
        captured["cost_context"] = context
        return _fake_result("cost", "cost")

    monkeypatch.setattr(PlannerAgent, "_safe_run", _capture_planner)
    monkeypatch.setattr(CostAgent, "_safe_run", _capture_cost)
    monkeypatch.setattr(
        EdgeCaseAgent, "_safe_run", lambda self, idea, context: _fake_result("edge", "edges")
    )
    monkeypatch.setattr(
        DocAgent, "_safe_run", lambda self, idea, context: _fake_result("doc", "prd")
    )

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "raw conversation transcript",
    }

    supervisor.invoke(state, config={"configurable": {"thread_id": "test"}})

    assert captured["cost_context"] == "FULL PLAN TEXT"


def test_planner_failure_falls_back_to_raw_context(monkeypatch):
    captured = {}

    def _fail_planner(self, idea, context):
        return {
            "agent_name": "planner",
            "output": "",
            "success": False,
            "error": "boom",
        }

    def _capture_cost(self, idea, context):
        captured["cost_context"] = context
        return _fake_result("cost", "cost")

    def _capture_edge(self, idea, context):
        captured["edge_context"] = context
        return _fake_result("edge", "edges")

    monkeypatch.setattr(PlannerAgent, "_safe_run", _fail_planner)
    monkeypatch.setattr(CostAgent, "_safe_run", _capture_cost)
    monkeypatch.setattr(EdgeCaseAgent, "_safe_run", _capture_edge)
    monkeypatch.setattr(
        DocAgent, "_safe_run", lambda self, idea, context: _fake_result("doc", "prd")
    )

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "raw conversation transcript",
    }

    result = supervisor.invoke(state, config={"configurable": {"thread_id": "test"}})

    assert result["planner_result"]["success"] is False
    assert captured["cost_context"] == "raw conversation transcript"
    assert captured["edge_context"] == "raw conversation transcript"
    assert result["doc_result"]["success"] is True


def test_planner_runs_before_cost_and_edge(monkeypatch):
    call_order = []

    def _order_planner(self, idea, context):
        call_order.append("planner")
        return _fake_result("planner", "plan")

    def _order_cost(self, idea, context):
        call_order.append("cost")
        return _fake_result("cost", "cost")

    def _order_edge(self, idea, context):
        call_order.append("edge")
        return _fake_result("edge", "edges")

    def _order_doc(self, idea, context):
        call_order.append("doc")
        return _fake_result("doc", "prd")

    monkeypatch.setattr(PlannerAgent, "_safe_run", _order_planner)
    monkeypatch.setattr(CostAgent, "_safe_run", _order_cost)
    monkeypatch.setattr(EdgeCaseAgent, "_safe_run", _order_edge)
    monkeypatch.setattr(DocAgent, "_safe_run", _order_doc)

    state = {
        "messages": [HumanMessage(content="plan it")],
        "idea": "build x",
        "context": "some context",
    }

    supervisor.invoke(state, config={"configurable": {"thread_id": "test"}})

    assert call_order[0] == "planner"
    assert set(call_order[1:3]) == {"cost", "edge"}
    assert call_order[3] == "doc"
