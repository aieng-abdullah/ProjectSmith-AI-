"""doc_node — streams the final PRD assembled from plan, cost, and edges."""

import logging
import time

from langchain_core.messages import AIMessage

from agents.state import AgentState
from llms.model import LLMService

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="doc")


def doc_node(state: AgentState) -> dict:
    """Stream PRD from idea + plan/cost/edges (each truncated to 500 chars)."""
    time.sleep(5)
    full_response = ""

    for chunk in llm.generate({
        **state,
        "messages": [],
        "user_input": f"""
Project idea: {state.get('user_input', '')}
Plan: {state.get('plan', '')[:500]}
Cost advice: {state.get('cost', '')[:500]}
Risks and edge cases: {state.get('edges', '')[:500]}
"""
    }):
        full_response += chunk

    return {
        "messages": [AIMessage(content=full_response)],
        "prd": full_response
    }