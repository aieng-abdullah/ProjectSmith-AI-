"""edge_case_node — streams risk analysis from plan, cost, and competitor context."""

import logging

from langchain_core.messages import AIMessage

from agents.state import AgentState
from agents.tools.web_search import format_search, search_competitors
from llms.model import LLMService

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="edge_case")


def edge_case_node(state: AgentState) -> dict:
    """Stream risk analysis from idea + full plan + competitor context."""
    competitor_data = format_search(search_competitors(state.get("user_input", "")))
    retry = state.get("retry_note", "")
    retry_block = f"\n\n{retry}" if retry else ""
    full_response = ""
    for chunk in llm.generate({
        **state,
        "messages": [],
        "user_input": f"""
Project idea: {state.get('user_input', '')}
Plan: {state.get('plan', '')}
Cost: {state.get('cost', '')}
Competitor context: {competitor_data}
{retry_block}
"""
    }):
        full_response += chunk

    return {
        "messages": [AIMessage(content=full_response)],
        "edges": full_response
    }