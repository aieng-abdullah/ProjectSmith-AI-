"""Tests for loop caps and per-user token budget enforcement."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException


class TestUserBudgetRegistry:
    """usage record_user_usage / user_tokens_today / user_budget_exceeded."""

    def setup_method(self):
        from llms.usage import reset

        reset()

    def test_accumulates_within_day(self):
        from llms.usage import record_user_usage, user_tokens_today

        record_user_usage("u1", 100)
        record_user_usage("u1", 250)
        assert user_tokens_today("u1") == 350
        assert user_tokens_today("u2") == 0

    def test_day_rollover_resets_total(self):
        from llms import usage

        # seed a stale (yesterday) bucket, then record today's tokens
        usage._user_usage["u1"] = ("2000-01-01", 499_999)
        usage.record_user_usage("u1", 10)
        assert usage.user_tokens_today("u1") == 10

    def test_budget_boundary(self):
        from llms.usage import record_user_usage, user_budget_exceeded

        record_user_usage("u1", 500)
        assert user_budget_exceeded("u1", 500) is False  # at cap: allowed
        assert user_budget_exceeded("u1", 499) is True  # over cap: blocked
        record_user_usage("u1", 1)
        assert user_budget_exceeded("u1", 500) is True

    def test_zero_budget_disables_check(self):
        from llms.usage import record_user_usage, user_budget_exceeded

        record_user_usage("u1", 10_000)
        assert user_budget_exceeded("u1", 0) is False

    def test_ignores_invalid_input(self):
        from llms.usage import record_user_usage, user_tokens_today

        record_user_usage("", 100)
        record_user_usage("u1", -5)
        record_user_usage("u1", "not-a-number")
        assert user_tokens_today("u1") == 0

    def test_reset_clears_user_usage(self):
        from llms.usage import record_user_usage, reset, user_tokens_today

        record_user_usage("u1", 100)
        reset()
        assert user_tokens_today("u1") == 0


class TestRecorderBindsUser:
    """UsageRecorder attributes tokens to the context-local user."""

    def setup_method(self):
        from llms.usage import reset, set_current_user

        reset()
        set_current_user(None)

    def test_records_to_current_user(self):
        from llms.usage import UsageRecorder, set_current_user, user_tokens_today

        set_current_user("u1")
        response = SimpleNamespace(
            llm_output={"token_usage": {"total_tokens": 42}}
        )
        UsageRecorder("chat").on_llm_end(response)
        assert user_tokens_today("u1") == 42

    def test_no_user_no_attribution(self):
        from llms.usage import UsageRecorder, user_tokens_today

        response = SimpleNamespace(
            llm_output={"token_usage": {"total_tokens": 42}}
        )
        UsageRecorder("chat").on_llm_end(response)
        assert user_tokens_today("u1") == 0


class TestGraphLoopCap:
    """make_config pins an explicit LangGraph recursion_limit."""

    def test_make_config_has_recursion_limit(self, monkeypatch):
        from api import main

        monkeypatch.setattr("api.main.load_memories", lambda *a, **k: "")
        config = main.make_config("u1", "t1")
        assert config["recursion_limit"] == main.GRAPH_RECURSION_LIMIT
        assert config["recursion_limit"] <= 25  # below LangGraph's default


class TestBudgetEnforcement:
    """_enforce_token_budget — 429 when the daily budget is blown."""

    def test_binds_current_user(self, monkeypatch):
        from api import main
        from llms import usage

        monkeypatch.setattr(
            usage, "user_budget_exceeded", lambda *a, **k: False
        )
        main._enforce_token_budget("u1")
        assert usage._current_user.get() == "u1"

    def test_raises_429_when_over_budget(self, monkeypatch):
        from api import main
        from llms import usage

        monkeypatch.setattr(
            usage, "user_budget_exceeded", lambda *a, **k: True
        )
        with pytest.raises(HTTPException) as exc:
            main._enforce_token_budget("u1")
        assert exc.value.status_code == 429
        assert exc.value.detail == "Daily token budget exceeded"
