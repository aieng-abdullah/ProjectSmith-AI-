"""Output contract validation — required-header gate with one retry."""

import logging

logger = logging.getLogger(__name__)


def validate_headers(output: str, required: list[str]) -> tuple[bool, list[str]]:
    """Check each required header appears (case-insensitive); return (pass, missing)."""
    if not output:
        return False, list(required)
    lower = output.lower()
    missing = [h for h in required if h.lower() not in lower]
    return (not missing, missing)


def build_retry_note(missing: list[str]) -> str:
    """Build corrective instruction for one retry after failed validation."""
    joined = ", ".join(missing)
    return (
        f"Missing required sections: {joined}. "
        "Rewrite the ENTIRE response with ALL required sections exactly as specified."
    )


def count_occurrences(text: str, sub: str) -> int:
    """Count case-insensitive occurrences of sub in text."""
    if not text or not sub:
        return 0
    return text.lower().count(sub.lower())


def validate_edge_risks(output: str) -> tuple[bool, list[str]]:
    """Edge-specific gate: min 6 risks + Severity/Mitigation/Trigger present."""
    required = ["Severity", "Mitigation", "Trigger"]
    ok, missing = validate_headers(output, required)
    risk_count = count_occurrences(output, "**Risk")
    if risk_count < 6:
        missing.append(f"**Risk (need >=6, got {risk_count})")
        ok = False
    return ok, missing
