"""Sanity/health eval: non-empty outputs, no error markers (fixtures only)."""

import pytest
from deepeval import assert_test
from deepeval.errors import MissingTestCaseParamsError
from deepeval.metrics import PatternMatchMetric

from tests.eval.conftest import make_case

# Non-empty + no error/traceback markers (fullmatch via (?s) and negative lookahead).
SANITY_PATTERN = r"(?s)(?!.*\[Error:)(?!.*Traceback \(most recent call last\))(?!.*RuntimeError:)(?!.*Internal server error).+"


def _sanity_metric() -> PatternMatchMetric:
    """Stock DeepEval metric: non-empty output with no error markers."""
    return PatternMatchMetric(pattern=SANITY_PATTERN, threshold=1.0, ignore_case=False)


@pytest.mark.parametrize("group", ["plan", "cost", "edges", "prd", "chat"])
def test_fixture_outputs_are_sane(fixtures, group):
    """Every good-path fixture passes stock PatternMatch sanity at threshold 1.0."""
    metric = _sanity_metric()
    for item in fixtures[group]:
        case = make_case(f"{group}/{item['name']}", item)
        assert_test(case, [metric])


@pytest.mark.parametrize("group", ["plan", "cost", "edges", "prd", "chat"])
def test_bad_fixtures_fail_sanity(fixtures, group):
    """Empty/error-marker outputs must fail stock sanity (score 0 or missing param)."""
    metric = _sanity_metric()
    if group == "chat":
        bad_items = fixtures["chat_bad"]
    else:
        bad_items = [
            {"name": f"empty_{group}", "input": "Idea: x", "actual_output": ""}
        ]
    for item in bad_items:
        case = make_case(f"bad/{group}/{item['name']}", item)
        # Empty actual_output → MissingTestCaseParamsError; markers → AssertionError.
        with pytest.raises((AssertionError, MissingTestCaseParamsError)):
            assert_test(case, [metric])
