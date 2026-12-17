"""doc_node — streams the final PRD assembled from plan, cost, and edges."""

import logging

from langchain_core.messages import AIMessage

from agents.state import AgentState
from llms.model import LLMService

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="doc")


def doc_node(state: AgentState) -> dict:
    """Stream PRD from idea + full plan/cost/edges (no truncation)."""
    full_response = ""
    retry = state.get("retry_note", "")
    retry_block = f"\n\n{retry}" if retry else ""

    for chunk in llm.generate({
        **state,
        "messages": [],
        "user_input": f"""
Project idea: {state.get('user_input', '')}
Plan: {state.get('plan', '')}
Cost advice: {state.get('cost', '')}
Risks and edge cases: {state.get('edges', '')}
{retry_block}
"""
    }):
        full_response += chunk

    return {
        "messages": [AIMessage(content=full_response)],
        "prd": full_response
    }