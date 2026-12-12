"""planner_node — streams the phased project plan from the raw idea."""

# planner.py
import logging

from langchain_core.messages import AIMessage

from agents.state import AgentState
from llms.model import LLMService

logger = logging.getLogger(__name__)
_service = LLMService(prompt_type="planner")


def planner_node(state: AgentState) -> dict:
    """Stream phased plan; forward chunks to stream_callback when set."""
    full_response = ""
    callback = state.get("stream_callback")
    user_input = state.get("user_input", "")
    retry = state.get("retry_note", "")
    if retry:
        user_input = f"{user_input}\n\n{retry}"

    for chunk in _service.generate({
        **state,
        "messages": [],
        "user_input": user_input
    }):
        full_response += chunk
        if callback:
            callback("planner", chunk)  # ← send chunk to UI

    return {
        "messages": [AIMessage(content=full_response)],
        "plan": full_response
    }