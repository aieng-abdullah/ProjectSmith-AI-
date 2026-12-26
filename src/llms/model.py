"""LLM Service — Groq-backed LangChain pipeline: PromptTemplate -> LLM -> OutputParser.

Handles prompt selection, LLM initialization, and response streaming.
"""

import logging

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_groq import ChatGroq

from agents.state import AgentState
from llms.config import settings
from llms.prompts import (
    advisor_prompt,
    chat_prompt,
    cost_prompt,
    doc_prompt,
    edge_case_prompt,
    planner_prompt,
)
from llms.usage import UsageRecorder

logger = logging.getLogger(__name__)


class LLMService:
    """Streams completions from a Groq model using a prompt_type template."""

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
        """Compose ChatGroq + prompt template + output parser into one runnable."""
        self.llm = ChatGroq(
            groq_api_key=settings.GROQ_API_KEY,
            model_name=settings.MODEL_NAME,
            temperature=settings.TEMPERATURE,
            streaming=self.streaming,
            **(
                {"reasoning_effort": settings.REASONING_EFFORT}
                if settings.REASONING_EFFORT
                else {}
            ),
        )

        prompt = self.get_prompt(self.prompt_type)

        parser = StrOutputParser()
        return prompt | self.llm | parser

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
            ("system", templates[prompt_type] + "\n\n{ltm_context}"),
            MessagesPlaceholder(variable_name="messages"),
            ("human", "{input}"),
        ])

    def generate(self, state: AgentState):
        """Yield streamed chunks; on failure yield an error marker, never raise."""
        try:
            ltm = state.get("ltm_context", "")

            payload = {
                "input":       state["user_input"],
                "messages":    state.get("messages", []),
                "ltm_context": ltm,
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
