"""ChatAgent — runs chat_node for single-turn conversational responses."""

# agents/sub_agents/chat_agent.py
from langchain_core.runnables import RunnableConfig

from agents.node.chat_node import chat_node
from agents.state import AgentState
from agents.sub_agents.base import BaseSubAgent
from agents.supervisor_state import SubAgentResult


class ChatAgent(BaseSubAgent):
    """Wraps chat_node; injects context as LTM memory for the turn."""

    name = "chat"

    def run(self, idea: str, context: str) -> SubAgentResult:
        """Build chat-mode AgentState and return the assistant reply."""
        state = AgentState(
            messages=[],
            user_input=idea,
            ready_to_plan=False,
            plan="",
            cost="",
            edges="",
            prd="",
            mode="chat"
        )
        config = RunnableConfig(configurable={"ltm_context": context})
        result = chat_node(state, config)
        messages = result.get("messages", [])
        output = messages[-1].content if messages else ""
        return SubAgentResult(
            agent_name=self.name,
            output=output,
            success=bool(output),
            error=None,
            latency_ms=None,
            attempts=1,
        )
