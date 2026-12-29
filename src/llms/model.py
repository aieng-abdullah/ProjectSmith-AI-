"""LLM Service — LangChain pipeline: PromptTemplate -> LLM -> OutputParser.

Provider selectable via LLM_PROVIDER: "groq" (prod default) or "google"
(Google AI Studio free tier, used by agent eval). Handles prompt selection,
LLM initialization, and response streaming.
"""

import logging

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_groq import ChatGroq

from agents.state import AgentState
from llms import guard
from llms.config import settings
from llms.prompts import (
    GUARD_BLOCK,
    advisor_prompt,
    chat_prompt,
    cost_prompt,
    doc_prompt,
    edge_case_prompt,
    planner_prompt,
)
from llms.usage import UsageRecorder

logger = logging.getLogger(__name__)

# Gemini free tier: thinking off — 8s/call vs >30s hangs with thinking on
_GEMINI_THINKING_BUDGET = 0


class LLMService:
    """Streams completions from the configured provider using a prompt_type template."""

    def __init__(
        self,
        prompt_type: str,
        streaming: bool = True,
        callbacks: list | None = None,
    ):
        """Build the chain for the given prompt type on construction."""
        self.prompt_type = prompt_type
        self.streaming = streaming
        self.callbacks = callbacks or []
        self.chain = self.build_chain()

    def build_chain(self):
        """Compose provider LLM + prompt template + output parser into one runnable."""
        self.llm = self._build_llm()

        prompt = self.get_prompt(self.prompt_type)

        parser = StrOutputParser()
        return prompt | self.llm | parser

    def _build_llm(self):
        """Return ChatGroq or ChatGoogleGenerativeAI per settings.LLM_PROVIDER."""
        if settings.LLM_PROVIDER == "google":
            from langchain_google_genai import ChatGoogleGenerativeAI

            kwargs: dict = {
                "model": settings.GEMINI_MODEL,
                "google_api_key": settings.GEMINI_API_KEY,
                "temperature": settings.TEMPERATURE,
                "streaming": self.streaming,
                "max_retries": 2,
                "timeout": settings.LLM_TIMEOUT_S,
                "max_output_tokens": settings.LLM_MAX_TOKENS,
            }
            # lite models reject thinkingConfig (400 invalid argument)
            if "lite" not in settings.GEMINI_MODEL.lower():
                kwargs["thinking_budget"] = _GEMINI_THINKING_BUDGET
            return ChatGoogleGenerativeAI(**kwargs)
        return ChatGroq(
            groq_api_key=settings.GROQ_API_KEY,
            model_name=settings.MODEL_NAME,
            temperature=settings.TEMPERATURE,
            streaming=self.streaming,
            request_timeout=settings.LLM_TIMEOUT_S,
            max_tokens=settings.LLM_MAX_TOKENS,
            **(
                {"reasoning_effort": settings.REASONING_EFFORT}
                if settings.REASONING_EFFORT
                else {}
            ),
        )

    def get_prompt(self, prompt_type: str):
        """Return ChatPromptTemplate for prompt_type; raise ValueError if unknown."""
        templates = {
            "advisor":   advisor_prompt,
            "chat":      chat_prompt,
            "planner":   planner_prompt,
            "cost":      cost_prompt,
            "edge_case": edge_case_prompt,
            "doc":       doc_prompt,
        }

        if prompt_type not in templates:
            raise ValueError(f"Invalid prompt type: '{prompt_type}'")

        return ChatPromptTemplate.from_messages([
            ("system", templates[prompt_type] + GUARD_BLOCK + "\n\n{ltm_context}"),
            MessagesPlaceholder(variable_name="messages"),
            ("human", "{input}"),
        ])

    def generate(self, state: AgentState):
        """Yield streamed chunks; on failure yield an error marker, never raise."""
        try:
            raw_input = state["user_input"]
            ltm = state.get("ltm_context", "")

            if guard.detect(raw_input):
                guard.log_detection(f"generate:{self.prompt_type}", raw_input)
            if ltm and guard.detect(ltm):
                guard.log_detection(f"ltm:{self.prompt_type}", ltm)

            payload = {
                "input":       guard.wrap_user(guard.sanitize(raw_input)),
                "messages":    state.get("messages", []),
                "ltm_context": guard.wrap_memory(guard.sanitize(ltm)) if ltm else "",
            }

            for chunk in self.chain.stream(
                payload,
                config={"callbacks": [UsageRecorder(self.prompt_type)]},
            ):
                if chunk:
                    yield chunk

        except KeyError as e:
            logger.error(f"Missing key in state: {e}")
            yield f"\n[Error: Missing state key {e}]"

        except Exception:
            logger.exception("Streaming failed")
            yield "\n[Error: Model response interrupted.]"
