"""Supervisor graph — intent routing, parallel fan-out (cost/edge), doc assembly."""

# agents/supervisor/supervisor.py
from langchain_core.messages import AIMessage
from langgraph.config import get_stream_writer
from langgraph.graph import END, StateGraph
from langgraph.types import Send

from agents.sub_agents.chat_agent import ChatAgent
from agents.sub_agents.cost_agent import CostAgent
from agents.sub_agents.doc_agent import DocAgent
from agents.sub_agents.edge_case_agent import EdgeCaseAgent
from agents.sub_agents.planner_agent import PlannerAgent
from agents.supervisor.router import classify_intent
from agents.supervisor_state import SupervisorState
from memory.stm import checkpointer


def _with_progress(name: str, fn):
    """Wrap a planning node to emit started/done progress events while streaming."""
    def wrapper(state, *args, **kwargs):
        """Emit started, run the node, emit done with the node update as data."""
        writer = get_stream_writer()
        writer({"node": name, "status": "started"})
        result = fn(state, *args, **kwargs)
        writer({"node": name, "status": "done", "data": result})
        return result

    return wrapper


def supervisor_node(state: SupervisorState) -> dict:
    """Classifies intent and routes to appropriate sub-agents."""
    intent = classify_intent(state.get("messages", []))
    return {"intent": intent}


def run_planner(state: SupervisorState) -> dict:
    """Runs PlannerAgent; stores output in planner_output for cost/edge fan-out."""
    agent = PlannerAgent()
    result = agent._safe_run(state["idea"], state.get("context", ""))
    return {
        "planner_result": result,
        "planner_output": result["output"],
        "plan": result["output"],
    }


def run_cost(state: SupervisorState) -> dict:
    """Runs CostAgent with real plan (falls back to raw idea if planner failed)."""
    agent = CostAgent()
    plan_ctx = state.get("planner_output") or state.get("context") or state.get("idea", "")
    result = agent._safe_run(state["idea"], plan_ctx)
    return {
        "cost_result": result,
        "cost": result["output"],
    }


def run_edge_case(state: SupervisorState) -> dict:
    """Runs EdgeCaseAgent with real plan (falls back to raw idea if planner failed)."""
    agent = EdgeCaseAgent()
    plan_ctx = state.get("planner_output") or state.get("context") or state.get("idea", "")
    result = agent._safe_run(state["idea"], plan_ctx)
    return {
        "edge_case_result": result,
        "edges": result["output"],
    }


def run_doc(state: SupervisorState) -> dict:
    """Runs DocAgent with structured plan/cost/edges from state."""
    agent = DocAgent()
    context = {
        "plan": state.get("plan") or "",
        "cost": state.get("cost") or "",
        "edges": state.get("edges") or "",
    }
    result = agent._safe_run(state["idea"], context)
    return {
        "doc_result": result,
        "prd": result["output"],
    }


def run_chat(state: SupervisorState, config) -> dict:
    """Runs ChatAgent with real LTM context from graph config."""
    agent = ChatAgent()
    ltm_context = config.get("configurable", {}).get("ltm_context", "")
    result = agent._safe_run(state["idea"], ltm_context)
    return {
        "chat_result": result,
        "messages": [AIMessage(content=result["output"])] if result["output"] else [],
    }


def route_from_supervisor(state: SupervisorState):
    """Routes based on intent."""
    intent = state.get("intent", "validate")

    if intent == "plan":
        return "planner"
    elif intent == "validate":
        return "chat"
    elif intent == "new":
        return "memory"
    elif intent == "memories":
        return "memory"
    elif intent == "clearmemory":
        return "memory"
    elif intent == "quit":
        return "memory"

    return "chat"


def route_after_planner(state: SupervisorState):
    """After planner completes, fan-out cost and edge_case in parallel."""
    return [
        Send("cost", state),
        Send("edge_case", state),
    ]


def route_after_doc(state: SupervisorState):
    """After doc completes, end."""
    return END


def build_supervisor():
    """Builds the supervisor graph."""
    builder = StateGraph(SupervisorState)

    # Add nodes (planning nodes wrapped with streaming progress events)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("planner", _with_progress("planner", run_planner))
    builder.add_node("cost", _with_progress("cost", run_cost))
    builder.add_node("edge_case", _with_progress("edge_case", run_edge_case))
    builder.add_node("doc", _with_progress("doc", run_doc))
    builder.add_node("chat", run_chat)
    builder.add_node(
        "memory",
        lambda s: {
            "memory_result": {
                "agent_name": "memory",
                "output": "",
                "success": True,
                "error": None,
            }
        },
    )

    # Entry point
    builder.set_entry_point("supervisor")

    # Supervisor routing: plan → planner; others → chat/memory
    builder.add_conditional_edges("supervisor", route_from_supervisor)

    # Planner → fan-out cost + edge_case (parallel) → doc
    builder.add_conditional_edges("planner", route_after_planner)
    builder.add_edge("cost", "doc")
    builder.add_edge("edge_case", "doc")

    # Doc → END
    builder.add_edge("doc", END)

    # Chat → END
    builder.add_edge("chat", END)

    # Memory → END
    builder.add_edge("memory", END)

    return builder.compile(checkpointer=checkpointer)


supervisor = build_supervisor()
