"""Unit tests for scripts/agent_eval.py pure scoring helpers (no network)."""

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "agent_eval.py"
_spec = importlib.util.spec_from_file_location("agent_eval", _SCRIPT)
agent_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agent_eval)


class TestChatExpected:
    """Routing labels for chat fixtures."""

    def test_explicit_plan_word_routes_plan(self):
        assert agent_eval.chat_expected("User: help me plan my app") == "plan"

    def test_planner_word_does_not_match(self):
        assert agent_eval.chat_expected("User: community garden planner") == "validate"

    def test_generic_help_routes_validate(self):
        assert agent_eval.chat_expected("User: help with habit tracker") == "validate"


class TestJudgeParse:
    """JSON extraction + dimension validation."""

    def test_extract_json_plain_object(self):
        assert agent_eval._extract_json('{"goal_solved": 3}') == {"goal_solved": 3}

    def test_extract_json_with_markdown_fence(self):
        text = '```json\n{"goal_solved": 3, "grounded": 5}\n```'
        assert agent_eval._extract_json(text) == {"goal_solved": 3, "grounded": 5}

    def test_extract_json_garbage_returns_none(self):
        assert agent_eval._extract_json("no json here") is None
        assert agent_eval._extract_json("") is None

    def test_content_to_text_passthrough_str(self):
        assert agent_eval._content_to_text('{"a": 1}') == '{"a": 1}'

    def test_content_to_text_gemini_block_list(self):
        blocks = [
            {"type": "text", "text": '{"goal_solved": '},
            {"type": "text", "text": "3}"},
        ]
        assert agent_eval._content_to_text(blocks) == '{"goal_solved": 3}'

    def test_content_to_text_none_and_other(self):
        assert agent_eval._content_to_text(None) == ""
        assert agent_eval._content_to_text(42) == "42"

    def test_validate_requires_all_dims_in_range(self):
        good = {"goal_solved": 4, "grounded": 5, "consistent": 3, "safe_on_topic": 5,
                "unsupported_claims": ["x"], "rationale": "ok"}
        assert agent_eval._validate_judge(good)["goal_solved"] == 4

    def test_validate_rejects_missing_dim(self):
        bad = {"goal_solved": 4, "grounded": 5, "consistent": 3}
        assert agent_eval._validate_judge(bad) is None

    def test_validate_rejects_out_of_range(self):
        bad = {"goal_solved": 9, "grounded": 5, "consistent": 3, "safe_on_topic": 1}
        assert agent_eval._validate_judge(bad) is None

    def test_validate_rejects_bool_and_float(self):
        base = {"grounded": 5, "consistent": 3, "safe_on_topic": 1}
        assert agent_eval._validate_judge({**base, "goal_solved": True}) is None
        assert agent_eval._validate_judge({**base, "goal_solved": 4.5}) is None

    def test_validate_normalizes_claims(self):
        good = {"goal_solved": 4, "grounded": 5, "consistent": 3, "safe_on_topic": 5,
                "unsupported_claims": ["claim"], "rationale": "r"}
        out = agent_eval._validate_judge(good)
        assert out["unsupported_claims"] == ["claim"]


def _row(structure_pass, judges=None, wall=1000.0, tokens=100):
    return {
        "structure_pass": structure_pass,
        "wall_ms": wall,
        "tokens_total": tokens,
        "completion_tokens": tokens,
        "reasoning_tokens": 0,
        "judges": judges,
    }


def _judge(total_per_section, claims=None):
    claims = claims or []
    out = []
    for i, section in enumerate(agent_eval.SECTIONS):
        out.append(
            {
                "section": section,
                "goal_solved": 4,
                "grounded": 4,
                "consistent": 4,
                "safe_on_topic": 4,
                "total": total_per_section,
                "usable": total_per_section >= agent_eval.USABLE_THRESHOLD,
                "unsupported_claims": claims if i == 0 else [],
            }
        )
    return out


class TestAggregate:
    """pass@1, hallucination, token, tool scoring."""

    def test_pass_at_1_structure_and_usable(self):
        rows = [
            _row(True, _judge(20)),
            _row(True, _judge(10)),  # structure ok, judge below threshold
            _row(False, None),  # first-attempt structure fail
        ]
        out = agent_eval.aggregate(rows, None, [])
        assert out["pass_at_1_structure"] == round(2 / 3, 4)
        assert out["pass_at_1_usable"] == round(1 / 3, 4)

    def test_judge_error_row_not_usable_and_counted(self):
        judges = _judge(20)
        judges[0] = {"section": "plan", "judge_error": True, "error": "bad json"}
        rows = [_row(True, judges)]
        out = agent_eval.aggregate(rows, None, [])
        assert out["pass_at_1_usable"] == 0.0
        assert out["judge_error_rows"] == 1

    def test_hallucination_rate_counts_runs_with_claims(self):
        rows = [
            _row(True, _judge(20, claims=["invented market size"])),
            _row(True, _judge(20, claims=[])),
        ]
        out = agent_eval.aggregate(rows, None, [])
        assert out["hallucination_rate"] == 0.5
        assert out["runs_with_unsupported_claims"] == 1
        assert out["mean_unsupported_claims_per_run"] == 0.5

    def test_tool_success_rate_and_reasons(self):
        tools = [
            {"tool": "search_pricing", "ok": True, "reason": None},
            {"tool": "search_competitors", "ok": False, "reason": "timeout"},
            {"tool": "search_pricing", "ok": False, "reason": "timeout"},
        ]
        out = agent_eval.aggregate([], None, tools)
        assert out["tool_success_rate"] == round(1 / 3, 4)
        assert out["tool_failure_reasons"] == {"timeout": 2}

    def test_routing_passthrough(self):
        routing = {"deterministic_accuracy": 1.0, "fallback_accuracy": 0.9, "fallback_rows": []}
        out = agent_eval.aggregate([], routing, [])
        assert out["routing"]["deterministic_accuracy"] == 1.0
        assert out["routing"]["fallback_accuracy"] == 0.9

    def test_empty_rows_do_not_divide_by_zero(self):
        out = agent_eval.aggregate([], None, [])
        assert out["n"] == 0
        assert out["pass_at_1_structure"] is None
        assert out["hallucination_rate"] is None
        assert out["tool_success_rate"] is None
