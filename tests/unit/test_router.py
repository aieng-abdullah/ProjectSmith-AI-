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
