from agents.sub_agents.base import BaseSubAgent


class CrashingAgent(BaseSubAgent):
    name = "crasher"

    def run(self, idea: str, context: str):
        raise RuntimeError("boom")


class FailThenPassAgent(BaseSubAgent):
    """First attempt returns failed result; second succeeds."""

    name = "flaky"

    def __init__(self):
        self.calls = 0

    def run(self, idea: str, context: str):
        self.calls += 1
        if self.calls == 1:
            return {
                "agent_name": self.name,
                "output": "",
                "success": False,
                "error": "empty or error output",
                "latency_ms": None,
                "attempts": 1,
            }
        return {
            "agent_name": self.name,
            "output": "plan text",
            "success": True,
            "error": None,
            "latency_ms": None,
            "attempts": 1,
        }


class AlwaysFailAgent(BaseSubAgent):
    name = "doomed"

    def __init__(self):
        self.calls = 0

    def run(self, idea: str, context: str):
        self.calls += 1
        return {
            "agent_name": self.name,
            "output": "",
            "success": False,
            "error": "empty or error output",
            "latency_ms": None,
            "attempts": 1,
        }


def test_safe_run_never_raises():
    agent = CrashingAgent()
    result = agent._safe_run("idea", "context")
    assert result["success"] is False
    assert result["agent_name"] == "crasher"
    assert result["error"] is not None


def test_safe_run_retries_exception_once():
    agent = CrashingAgent()
    result = agent._safe_run("idea", "context")
    assert result["attempts"] == 2


def test_safe_run_recovers_on_second_attempt():
    agent = FailThenPassAgent()
    result = agent._safe_run("idea", "context")
    assert result["success"] is True
    assert result["output"] == "plan text"
    assert result["attempts"] == 2
    assert agent.calls == 2


def test_safe_run_clean_first_pass_attempts_one():
    class PassAgent(BaseSubAgent):
        name = "ok"

        def run(self, idea: str, context: str):
            return {
                "agent_name": self.name,
                "output": "x",
                "success": True,
                "error": None,
                "latency_ms": None,
                "attempts": 1,
            }

    result = PassAgent()._safe_run("idea", "context")
    assert result["success"] is True
    assert result["attempts"] == 1


def test_safe_run_fails_after_two_attempts():
    agent = AlwaysFailAgent()
    result = agent._safe_run("idea", "context")
    assert result["success"] is False
    assert result["attempts"] == 2
    assert agent.calls == 2
