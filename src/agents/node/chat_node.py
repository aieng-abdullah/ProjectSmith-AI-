"""chat_node.py — Defines the chat graph node that streams LLM responses using short and long-term memory context."""


import logging

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer

from agents.state import AgentState
from llms.model import LLMService
from memory.stm_manager import trim

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="chat")


def chat_node(state: AgentState, config: RunnableConfig) -> dict:
    """Streams a chat response from the LLM using trimmed STM and injected LTM context."""
    ltm_context = config.get("configurable", {}).get("ltm_context", "")
    try:
        writer = get_stream_writer()
    except Exception:
        writer = None

    full_response = ""
    for chunk in llm.generate({
        **state,
        "messages":    trim(state.get("messages", [])),
        "user_input":  state.get("user_input", ""),
        "ltm_context": ltm_context,
    }):
        full_response += chunk
        if writer and chunk:
            writer({"node": "chat", "status": "delta", "data": {"text": chunk}})

    return {
        "messages": [AIMessage(content=full_response)],
    }