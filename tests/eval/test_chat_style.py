"""Chat style eval: no emoji, no error markers, useful length (fixtures only)."""

import pytest
from deepeval import assert_test
from deepeval.errors import MissingTestCaseParamsError
from deepeval.metrics import PatternMatchMetric

from tests.eval.conftest import make_case

# Good chat: non-empty, no error markers, no emoji, length 20..4000.
CHAT_STYLE_PATTERN = (
    r"(?s)(?!.*\[Error:)(?!.*Traceback \(most recent call last\))"
    r"(?!.*RuntimeError:)(?!.*[\U0001F300-\U0001FAFF⬀-⯿\U00002600-\U000027BF])"
    r".{20,4000}"
)


def _style_metric() -> PatternMatchMetric:
    """Stock DeepEval metric: clean chat style (length + no emoji/errors)."""
    return PatternMatchMetric(pattern=CHAT_STYLE_PATTERN, threshold=1.0)


def _expect_fail(case) -> None:
    """Bad output must fail metric: score 0 (AssertionError) or empty param."""
    with pytest.raises((AssertionError, MissingTestCaseParamsError)):
        assert_test(case, [_style_metric()])


def test_good_chat_replies_pass_style(fixtures):
    """Well-formed advisor replies pass stock PatternMatch style."""
    metric = _style_metric()
    for item in fixtures["chat"]:
        assert_test(make_case(item["name"], item), [metric])


def test_bad_chat_replies_fail_style(fixtures):
    """Error markers / empty / leaky replies fail stock style pattern."""
    for item in fixtures["chat_bad"]:
        _expect_fail(make_case(item["name"], item))


def test_chat_style_rejects_emoji():
    """Emoji in UI-facing reply fails stock PatternMatch (no-emoji design rule)."""
    case = make_case(
        "emoji",
        {
            "input": "User: hi",
            "actual_output": "Sure thing! 🎉 Let's build your SaaS idea today, friend.",
        },
    )
    _expect_fail(case)


def test_bad_chat_also_fails_sanity(fixtures):
    """Error-marker fixtures must fail the stock sanity pattern too."""
    from tests.eval.test_sanity import _sanity_metric

    for item in fixtures["chat_bad"]:
        with pytest.raises((AssertionError, MissingTestCaseParamsError)):
            assert_test(make_case(item["name"], item), [_sanity_metric()])
