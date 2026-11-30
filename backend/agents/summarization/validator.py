"""Validator for SaarAgent summary responses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ValidationOutcome:
    """Result of validating a Saar summary response."""
    status: str  # "success" or "failed"
    error_kind: str | None = None
    errors: list[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


def validate_saar_response(summary: dict[str, Any]) -> ValidationOutcome:
    """Validate a SaarAgent summary response.

    Args:
        summary: The summary dict with title, overview, sections, key_points, etc.

    Returns:
        ValidationOutcome with status, error_kind, and errors.
    """
    if not isinstance(summary, dict):
        return ValidationOutcome(
            status="failed",
            error_kind="invalid_type",
            errors=["Summary must be a dictionary."],
        )

    # Check for empty sections
    sections = summary.get("sections")
    if sections is not None and isinstance(sections, list) and len(sections) == 0:
        return ValidationOutcome(
            status="failed",
            error_kind="empty_sections",
            errors=["Summary sections are empty; at least one section is required."],
        )

    # Check for empty key_points
    key_points = summary.get("key_points")
    if key_points is not None and isinstance(key_points, list) and len(key_points) == 0:
        return ValidationOutcome(
            status="failed",
            error_kind="empty_key_points",
            errors=["Summary key points are empty; at least one key point is required."],
        )

    # Check for empty overview
    overview = summary.get("overview")
    if overview is not None and isinstance(overview, str) and not overview.strip():
        return ValidationOutcome(
            status="failed",
            error_kind="empty_overview",
            errors=["Summary overview is empty."],
        )

    return ValidationOutcome(status="success")


__all__ = ["ValidationOutcome", "validate_saar_response"]
