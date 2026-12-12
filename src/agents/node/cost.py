"""cost_node — streams budget/stack advice from plan and web pricing data."""

import logging

from langchain_core.messages import AIMessage

from agents.state import AgentState
from agents.tools.web_search import format_search, search_pricing
from llms.model import LLMService

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="cost")


def cost_node(state: AgentState) -> dict:
    """Stream cost advice from idea + full plan + web pricing data."""
    pricing_data = format_search(search_pricing(state.get("user_input", "")))
    retry = state.get("retry_note", "")
    retry_block = f"\n\n{retry}" if retry else ""
    full_response = ""
    for chunk in llm.generate({
        **state,
        "messages": [],
        "user_input": f"""
Project idea: {state.get('user_input', '')}
Plan: {state.get('plan', '')}
Real pricing data from web: {pricing_data}
{retry_block}
"""
    }):
        full_response += chunk

    return {
        "messages": [AIMessage(content=full_response)],
        "cost": full_response
    }