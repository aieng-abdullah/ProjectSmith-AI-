from unittest.mock import Mock

import pytest
from langchain_core.messages import HumanMessage

from agents.supervisor.router import PLAN_TRIGGERS, classify_intent


@pytest.mark.parametrize("trigger", sorted(PLAN_TRIGGERS))
def test_plan_triggers_never_call_llm(monkeypatch, trigger):
    mock_generate = Mock()
    monkeypatch.setattr("agents.supervisor.router.llm.generate", mock_generate)

    intent = classify_intent([HumanMessage(content=trigger)])

    assert intent == "plan"
    mock_generate.assert_not_called()


def test_llm_fallback_consumes_generator(monkeypatch):
    mock_generate = Mock(return_value=iter(["valid"]))
    monkeypatch.setattr("agents.supervisor.router.llm.generate", mock_generate)

    intent = classify_intent([HumanMessage(content="maybe later")])

    assert intent == "validate"
    mock_generate.assert_called_once()


def test_llm_fallback_empty_generator_defaults_validate(monkeypatch):
    mock_generate = Mock(return_value=iter([]))
    monkeypatch.setattr("agents.supervisor.router.llm.generate", mock_generate)

    intent = classify_intent([HumanMessage(content="maybe later")])

    assert intent == "validate"


def test_empty_messages_defaults_validate_without_llm(monkeypatch):
    mock_generate = Mock()
    monkeypatch.setattr("agents.supervisor.router.llm.generate", mock_generate)

    assert classify_intent([]) == "validate"
    mock_generate.assert_not_called()


def test_llm_fallback_accepts_plan(monkeypatch):
    mock_generate = Mock(return_value=iter(["plan"]))
    monkeypatch.setattr("agents.supervisor.router.llm.generate", mock_generate)

    intent = classify_intent([HumanMessage(content="can you map this out for me?")])

    assert intent == "plan"
    mock_generate.assert_called_once()


def test_classify_prompt_includes_plan_verb_rule(monkeypatch):
    """P2: fallback prompt carries the 'verb plan → plan' rule (target ≥0.95)."""
    mock_generate = Mock(return_value=iter(["validate"]))
    monkeypatch.setattr("agents.supervisor.router.llm.generate", mock_generate)

    classify_intent([HumanMessage(content="help me plan my app")])

    state = mock_generate.call_args.args[0]
    assert "verb 'plan'" in state["user_input"]


def test_classify_prompt_wraps_untrusted_content(monkeypatch):
    """Router content enters the classify prompt as tagged untrusted data."""
    mock_generate = Mock(return_value=iter(["validate"]))
    monkeypatch.setattr("agents.supervisor.router.llm.generate", mock_generate)

    classify_intent([HumanMessage(content="some ambiguous message")])

    state = mock_generate.call_args.args[0]
    assert "<untrusted_input>" in state["user_input"]
