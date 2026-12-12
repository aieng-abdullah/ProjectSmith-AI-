"""Supervisor intent router — deterministic command matching with LLM fallback."""

# agents/supervisor/router.py
import logging

from llms.model import LLMService

logger = logging.getLogger(__name__)

llm = LLMService(prompt_type="chat")

PLAN_TRIGGERS = {
    "plan it",
    "plan this",
    "build it",
    "let's plan",
    "lets plan",
    "go",
    "start planning",
}


def classify_intent(messages: list) -> str:
    """
    Classifies user intent deterministically for known commands.
    Falls back to LLM for ambiguous messages.
    Unknown defaults to 'validate'.
    """
    if not messages:
        return "validate"
    
    last_message = messages[-1]
    content = last_message.content.lower() if hasattr(last_message, 'content') else str(last_message)
    
    # Deterministic routing for known commands
    if content.strip() in PLAN_TRIGGERS:
        return "plan"
    elif content.strip() == "new":
        return "new"
    elif content.strip() == "memories":
        return "memories"
    elif content.strip() == "clearmemory":
        return "clearmemory"
    elif content.strip() == "quit":
        return "quit"
    
    # LLM fallback for ambiguous messages
    try:
        response = next(llm.generate({
            "messages": messages,
            "user_input": f"Classify this message as one of: plan, validate, new, memories, clearmemory, quit. Message: {content}"
        }), "")
        intent = response.strip().lower()
        valid_intents = ["plan", "validate", "new", "memories", "clearmemory", "quit"]
        if intent in valid_intents:
            return intent
    except Exception:
        logger.warning("LLM intent classification failed; defaulting to validate", exc_info=True)

    # Default to validate
    return "validate"
