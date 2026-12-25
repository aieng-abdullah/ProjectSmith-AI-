"""Plan structure eval: headers, risks, PRD sections (fixtures only, stock DeepEval)."""

import pytest
from deepeval import assert_test
from deepeval.metrics import PatternMatchMetric

from tests.eval.conftest import make_case

PLAN_PATTERN = (
    r"(?s).*## Assumptions.*## Phases.*## Scope.*## First 5 steps.*"
)
COST_PATTERN = (
    r"(?s).*## One-time.*## Monthly.*## Free-tier path.*## Total \(3 months\).*"
)
# ≥6 risks each with required fields (Severity, Likelihood, Mitigation, Trigger).
EDGE_PATTERN = (
    r"(?s).*"
    r"(?:\*\*Risk\b.*){6,}"
    r".*\*\*Severity:\*\*.*\*\*Likelihood:\*\*.*\*\*Mitigation:\*\*.*\*\*Trigger signal:\*\*.*"
)
PRD_PATTERN = (
    r"(?s).*## Summary.*## Problem.*## Assumptions.*## Requirements.*## Phases"
    r".*## Cost.*## Risks.*## Non-goals.*## Open questions.*"
)


def _metric(pattern: str) -> PatternMatchMetric:
    """Stock DeepEval PatternMatch at threshold 1.0."""
    return PatternMatchMetric(pattern=pattern, threshold=1.0, ignore_case=True)


@pytest.mark.parametrize("group", ["plan"])
def test_plan_structure_all_fixtures(fixtures, group):
    """Every plan fixture has Assumptions/Phases/Scope/First 5 steps."""
    metric = _metric(PLAN_PATTERN)
    for item in fixtures[group]:
        assert_test(make_case(f"{group}/{item['name']}", item), [metric])


@pytest.mark.parametrize("group", ["cost"])
def test_cost_structure_all_fixtures(fixtures, group):
    """Every cost fixture has One-time/Monthly/Free-tier/Total headers."""
    metric = _metric(COST_PATTERN)
    for item in fixtures[group]:
        assert_test(make_case(f"{group}/{item['name']}", item), [metric])


def test_edge_risks_min_six(fixtures):
    """Every edge fixture has ≥6 risks with required fields."""
    metric = _metric(EDGE_PATTERN)
    for item in fixtures["edges"]:
        assert_test(make_case(f"edges/{item['name']}", item), [metric])


def test_prd_nine_sections(fixtures):
    """Every PRD fixture has all 9 required section headers."""
    metric = _metric(PRD_PATTERN)
    for item in fixtures["prd"]:
        assert_test(make_case(f"prd/{item['name']}", item), [metric])


def test_plan_structure_fails_when_header_missing():
    """Missing a required header fails stock PatternMatch (not a rubber stamp)."""
    metric = _metric(PLAN_PATTERN)
    case = make_case(
        "missing_scope",
        {
            "input": "Idea: x",
            "actual_output": "## Assumptions\na\n## Phases\np\n## First 5 steps\n1\n",
        },
    )
    with pytest.raises(AssertionError):
        assert_test(case, [metric])


def test_edge_metric_fails_below_six_risks():
    """Fewer than 6 risks fails stock edge PatternMatch."""
    metric = _metric(EDGE_PATTERN)
    case = make_case(
        "three_risks",
        {
            "input": "Idea: x",
            "actual_output": "\n".join(
                f"**Risk {i} — n**\n- **Severity:** High\n- **Likelihood:** Low\n"
                f"- **What & impact:** a\n- **Mitigation:** b\n- **Trigger signal:** c\n"
                for i in range(1, 4)
            ),
        },
    )
    with pytest.raises(AssertionError):
        assert_test(case, [metric])


def test_prd_metric_fails_when_section_missing():
    """Missing one PRD section fails stock PRD PatternMatch."""
    metric = _metric(PRD_PATTERN)
    case = make_case(
        "prd_missing",
        {
            "input": "Idea: x",
            "actual_output": "## Summary\ns\n## Problem\np\n",
        },
    )
    with pytest.raises(AssertionError):
        assert_test(case, [metric])
