"""edge_case_node — streams risk analysis from plan and cost context."""

import logging
from langchain_core.messages import AIMessage
from agents.state import AgentState
from llms.model import LLMService
from memory.stm_manager import trim
import time

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="edge_case")


def edge_case_node(state: AgentState) -> dict:
    """Stream risk analysis from idea + plan/cost context."""
    time.sleep(5)
    full_response = ""
    for chunk in llm.generate({
        **state,
        "messages": [],
        "user_input": f"""
Project idea: {state.get('user_input', '')}
Plan: {state.get('plan', '')[:500]}
Cost: {state.get('cost', '')[:500]}
"""
    }):
        full_response += chunk

    return {
        "messages": [AIMessage(content=full_response)],
        "edges": full_response
    }