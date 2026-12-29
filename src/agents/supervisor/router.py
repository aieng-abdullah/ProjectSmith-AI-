"""Supervisor intent router — deterministic command matching with LLM fallback."""

# agents/supervisor/router.py
import logging

from llms import guard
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
    content = last_message.content if hasattr(last_message, 'content') else str(last_message)
    content = guard.sanitize(str(content))
    if guard.detect(content):
        guard.log_detection("router", content)
    content = content.lower()

    # Deterministic routing for known commands
    if content.strip() in PLAN_TRIGGERS:
        logger.info("router hit deterministic plan trigger=%r", content.strip())
        return "plan"

    # LLM fallback for ambiguous messages
    try:
        response = next(llm.generate({
            "messages": messages,
            "user_input": (
                "Classify this message as one of: plan, validate. "
                "Rule: if the message contains the verb 'plan' (e.g. 'help me "
                "plan my app', 'plan the marketing'), answer plan. Otherwise "
                "answer validate. "
                f"Message: {guard.wrap_user(content)}"
            )
        }), "")
        intent = response.strip().lower()
        if intent in ("plan", "validate"):
            return intent
    except Exception:
        logger.warning("LLM intent classification failed; defaulting to validate", exc_info=True)

    # Default to validate
    return "validate"
