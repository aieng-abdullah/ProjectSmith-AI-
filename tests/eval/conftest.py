"""Shared fixtures for DeepEval agent eval suite (stock metrics only)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from deepeval.telemetry import telemetry_opt_out
from deepeval.test_case import LLMTestCase

FIXTURES_PATH = Path(__file__).parent / "fixtures.json"


@pytest.fixture(scope="session", autouse=True)
def _opt_out_telemetry():
    """Disable DeepEval telemetry for offline CI runs."""
    try:
        telemetry_opt_out()
    except Exception:
        pass


@pytest.fixture(scope="session")
def fixtures() -> dict:
    """Load fixture cases from fixtures.json."""
    return json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))


def make_case(name: str, item: dict) -> LLMTestCase:
    """Build an LLMTestCase from a fixture entry."""
    return LLMTestCase(
        input=item["input"],
        actual_output=item["actual_output"],
        name=name,
        tags=["fixtures", "eval"],
    )
