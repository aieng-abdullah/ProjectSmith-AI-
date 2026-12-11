"""STM — in-memory LangGraph checkpointer (lost on restart)."""

import logging

from langgraph.checkpoint.memory import MemorySaver

logger = logging.getLogger(__name__)

def get_checkpointer():
    """Create and return a fresh MemorySaver checkpointer."""
    checkpointer = MemorySaver()
    logger.info("Short term memory ready (in-memory)")
    return checkpointer

checkpointer = get_checkpointer()