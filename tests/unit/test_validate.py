"""Unit tests for output contract validation."""

from llms.validate import (
    build_retry_note,
    count_occurrences,
    validate_edge_risks,
    validate_headers,
)


def test_validate_headers_pass():
    out = "## Assumptions\nx\n## Phases\ny\n## Scope\nz\n## First 5 steps\n1"
    required = ["## Assumptions", "## Phases", "## Scope", "## First 5 steps"]
    ok, missing = validate_headers(out, required)
    assert ok is True
    assert missing == []


def test_validate_headers_case_insensitive():
    ok, _ = validate_headers("## assumptions", ["## Assumptions"])
    assert ok is True


def test_validate_headers_missing():
    ok, missing = validate_headers("only partial", ["## Assumptions", "## Phases"])
    assert ok is False
    assert missing == ["## Assumptions", "## Phases"]


def test_validate_headers_empty_output():
    ok, missing = validate_headers("", ["## A"])
    assert ok is False
    assert missing == ["## A"]


def test_build_retry_note_mentions_missing():
    note = build_retry_note(["## Assumptions", "## Scope"])
    assert "## Assumptions" in note
    assert "## Scope" in note
    assert "Rewrite" in note


def test_count_occurrences():
    assert count_occurrences("Risk risk RISK", "risk") == 3
    assert count_occurrences("", "risk") == 0


def _edge_output(n: int) -> str:
    parts = []
    for i in range(1, n + 1):
        parts.append(
            f"**Risk {i} — name**\n"
            "- **Severity:** High\n"
            "- **Likelihood:** Low\n"
            "- **What & impact:** x\n"
            "- **Mitigation:** y\n"
            "- **Trigger signal:** z\n"
        )
    return "\n".join(parts)


def test_validate_edge_risks_pass_min_6():
    ok, missing = validate_edge_risks(_edge_output(6))
    assert ok is True
    assert missing == []


def test_validate_edge_risks_fail_below_6():
    ok, missing = validate_edge_risks(_edge_output(3))
    assert ok is False
    assert any("Risk" in m for m in missing)


def test_validate_edge_risks_missing_severity():
    out = _edge_output(6).replace("Severity", "Bad")
    ok, missing = validate_edge_risks(out)
    assert ok is False
    assert "Severity" in missing
