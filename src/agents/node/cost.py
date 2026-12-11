"""cost_node — streams budget/stack advice from plan and web pricing data."""

import logging
import time

from langchain_core.messages import AIMessage

from agents.state import AgentState
from agents.tools.web_search import search_pricing
from llms.model import LLMService

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="cost")


def cost_node(state: AgentState) -> dict:
    """Stream cost advice from idea + plan[:500] + web pricing data."""
    time.sleep(5)
    pricing_data = search_pricing(state.get("user_input", ""))
    full_response = ""
    for chunk in llm.generate({
        **state,
        "messages": [],
        "user_input": f"""
Project idea: {state.get('user_input', '')}
Plan: {state.get('plan', '')[:500]}
Real pricing data from web: {pricing_data}
"""
    }):
        full_response += chunk

    return {
        "messages": [AIMessage(content=full_response)],
        "cost": full_response
    }