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
        logger.info("router hit deterministic plan trigger=%r", content.strip())
        return "plan"

    # LLM fallback for ambiguous messages
    try:
        response = next(llm.generate({
            "messages": messages,
            "user_input": f"Classify this message as one of: plan, validate. Message: {content}"
        }), "")
        intent = response.strip().lower()
        if intent in ("plan", "validate"):
            return intent
    except Exception:
        logger.warning("LLM intent classification failed; defaulting to validate", exc_info=True)

    # Default to validate
    return "validate"
