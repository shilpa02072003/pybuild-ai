"""Parsers and validators for structured agent outputs."""

from __future__ import annotations

import json
from typing import Any

from pybuild.agents.models import RequirementAnalysis
from pybuild.agents.prompts import REQUIREMENT_SCHEMA_FIELDS
from pybuild.core.exceptions import RequirementAnalysisError


def _strip_optional_json_fence(raw_text: str) -> str:
    """Remove a single outer Markdown JSON code fence if present."""
    stripped = raw_text.strip()
    if not (stripped.startswith("```") and stripped.endswith("```")):
        return stripped

    lines = stripped.splitlines()
    if len(lines) < 3:
        return stripped

    first_line = lines[0].strip().lower()
    if first_line not in {"```", "```json"}:
        return stripped

    return "\n".join(lines[1:-1]).strip()


def _validate_payload_mapping(payload: Any) -> dict[str, Any]:
    """Ensure parsed JSON is a dictionary containing all required schema keys."""
    if not isinstance(payload, dict):
        raise RequirementAnalysisError(
            "Requirement analysis response must be a JSON object, "
            f"got {type(payload).__name__}."
        )

    missing_fields = [
        field_name
        for field_name in REQUIREMENT_SCHEMA_FIELDS
        if field_name not in payload
    ]
    if missing_fields:
        missing_str = ", ".join(missing_fields)
        raise RequirementAnalysisError(
            f"Requirement analysis JSON is missing required field(s): {missing_str}."
        )

    return payload


def parse_requirement_analysis(raw_response: str) -> RequirementAnalysis:
    """Parse and validate a raw LLM JSON response into ``RequirementAnalysis``.

    Args:
        raw_response: Raw text returned by an ``LLMProvider``.

    Returns:
        Validated ``RequirementAnalysis`` instance.

    Raises:
        RequirementAnalysisError: If the response is empty, malformed JSON,
            missing required fields, or contains invalid field types.
    """
    if not isinstance(raw_response, str) or not raw_response.strip():
        raise RequirementAnalysisError(
            "Requirement analysis response must be a non-empty string."
        )

    candidate = _strip_optional_json_fence(raw_response)
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise RequirementAnalysisError(
            f"Failed to parse requirement analysis JSON: {exc.msg} "
            f"(line {exc.lineno}, column {exc.colno})."
        ) from exc

    data = _validate_payload_mapping(parsed)

    return RequirementAnalysis(
        problem_summary=data["problem_summary"],
        functional_requirements=data["functional_requirements"],
        inputs=data["inputs"],
        outputs=data["outputs"],
        constraints=data["constraints"],
        edge_cases=data["edge_cases"],
        acceptance_criteria=data["acceptance_criteria"],
        assumptions=data["assumptions"],
        clarification_questions=data["clarification_questions"],
    )
