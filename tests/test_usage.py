"""Tests for the token usage registry and LangChain callback recorder."""

from types import SimpleNamespace


class TestUsageRegistry:
    """record / snapshot / reset semantics."""

    def test_record_accumulates_counters(self):
        from llms.usage import record, reset, snapshot

        reset()
        record("doc", {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150})
        record("doc", {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15})
        snap = snapshot()
        assert snap["doc"]["prompt_tokens"] == 110
        assert snap["doc"]["completion_tokens"] == 55
        assert snap["doc"]["total_tokens"] == 165

    def test_record_keeps_prompt_types_separate(self):
        from llms.usage import record, reset, snapshot

        reset()
        record("cost", {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2})
        record("edge_case", {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20})
        snap = snapshot()
        assert snap["cost"]["total_tokens"] == 2
        assert snap["edge_case"]["total_tokens"] == 20

    def test_record_nested_reasoning_tokens(self):
        from llms.usage import record, reset, snapshot

        reset()
        record(
            "planner",
            {
                "prompt_tokens": 10,
                "completion_tokens": 40,
                "total_tokens": 50,
                "completion_tokens_details": {"reasoning_tokens": 30},
            },
        )
        assert snapshot()["planner"]["reasoning_tokens"] == 30

    def test_record_ignores_empty_and_non_dict(self):
        from llms.usage import record, reset, snapshot

        reset()
        record("doc", None)
        record("doc", {})
        record("doc", "not-a-dict")
        assert snapshot() == {}

    def test_reset_clears_all(self):
        from llms.usage import record, reset, snapshot

        reset()
        record("doc", {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2})
        reset()
        assert snapshot() == {}

    def test_snapshot_is_a_copy(self):
        from llms.usage import record, reset, snapshot

        reset()
        record("doc", {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2})
        snap = snapshot()
        snap["doc"]["total_tokens"] = 999
        assert snapshot()["doc"]["total_tokens"] == 2


class TestUsageRecorder:
    """LangChain on_llm_end callback wiring."""

    def test_on_llm_end_records_token_usage(self):
        from llms.usage import UsageRecorder, reset, snapshot

        reset()
        response = SimpleNamespace(
            llm_output={"token_usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}}
        )
        UsageRecorder("chat").on_llm_end(response)
        assert snapshot()["chat"]["total_tokens"] == 10

    def test_on_llm_end_tolerates_missing_output(self):
        from llms.usage import reset, snapshot
        from llms.usage import UsageRecorder

        reset()
        UsageRecorder("chat").on_llm_end(SimpleNamespace(llm_output=None))
        UsageRecorder("chat").on_llm_end(SimpleNamespace())
        assert snapshot() == {}


class TestExtractTokenUsage:
    """Fallback chain: llm_output → response_metadata → usage_metadata."""

    def test_prefers_llm_output_token_usage(self):
        from llms.usage import _extract_token_usage

        response = SimpleNamespace(
            llm_output={"token_usage": {"total_tokens": 10}},
            generations=None,
        )
        assert _extract_token_usage(response) == {"total_tokens": 10}

    def test_streaming_falls_back_to_message_response_metadata(self):
        from llms.usage import _extract_token_usage

        message = SimpleNamespace(
            response_metadata={"token_usage": {"total_tokens": 42}},
            usage_metadata=None,
        )
        generation = SimpleNamespace(message=message)
        response = SimpleNamespace(
            llm_output=None,
            generations=[[generation]],
        )
        assert _extract_token_usage(response) == {"total_tokens": 42}

    def test_streaming_falls_back_to_usage_metadata(self):
        from llms.usage import _extract_token_usage

        message = SimpleNamespace(
            response_metadata={},
            usage_metadata={"input_tokens": 5, "output_tokens": 7, "total_tokens": 12},
        )
        generation = SimpleNamespace(message=message)
        response = SimpleNamespace(llm_output={}, generations=[[generation]])
        assert _extract_token_usage(response) == {
            "prompt_tokens": 5,
            "completion_tokens": 7,
            "total_tokens": 12,
        }

    def test_returns_none_when_nothing_available(self):
        from llms.usage import _extract_token_usage

        assert _extract_token_usage(SimpleNamespace(llm_output=None, generations=[])) is None
        assert _extract_token_usage(SimpleNamespace()) is None
