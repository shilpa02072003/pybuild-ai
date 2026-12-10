"""Structured data models for requirement analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pybuild.core.exceptions import RequirementAnalysisError

_LIST_FIELD_NAMES: tuple[str, ...] = (
    "functional_requirements",
    "inputs",
    "outputs",
    "constraints",
    "edge_cases",
    "acceptance_criteria",
    "assumptions",
    "clarification_questions",
)


def _validate_string_list(value: object, field_name: str) -> list[str]:
    """Validate that ``value`` is a list of non-empty strings and return a copy."""
    if not isinstance(value, list):
        raise RequirementAnalysisError(
            f"Field '{field_name}' must be a list of strings, "
            f"got {type(value).__name__}."
        )

    cleaned: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise RequirementAnalysisError(
                f"Field '{field_name}' item at index {index} must be a string, "
                f"got {type(item).__name__}."
            )
        stripped = item.strip()
        if not stripped:
            raise RequirementAnalysisError(
                f"Field '{field_name}' item at index {index} must not be empty."
            )
        cleaned.append(stripped)
    return cleaned


@dataclass
class RequirementAnalysis:
    """Validated structured specification derived from a user's Python request.

    Attributes:
        problem_summary: Concise summary of the problem to solve.
        functional_requirements: Specific behaviors the solution must implement.
        inputs: Expected inputs, parameters, or data formats.
        outputs: Expected return values, side effects, or produced artifacts.
        constraints: Technical, performance, compatibility, or library constraints.
        edge_cases: Boundary conditions and error/exceptional scenarios to handle.
        acceptance_criteria: Verifiable conditions defining a complete solution.
        assumptions: Reasonable assumptions made where details were unspecified.
        clarification_questions: Important unresolved questions for the user.
    """

    problem_summary: str
    functional_requirements: list[str] = field(default_factory=list)
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    edge_cases: list[str] = field(default_factory=list)
    acceptance_criteria: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    clarification_questions: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.problem_summary, str) or not self.problem_summary.strip():
            raise RequirementAnalysisError(
                "Field 'problem_summary' must be a non-empty string."
            )
        self.problem_summary = self.problem_summary.strip()

        for field_name in _LIST_FIELD_NAMES:
            validated_list = _validate_string_list(getattr(self, field_name), field_name)
            setattr(self, field_name, validated_list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the requirement analysis into a plain dictionary."""
        return {
            "problem_summary": self.problem_summary,
            "functional_requirements": list(self.functional_requirements),
            "inputs": list(self.inputs),
            "outputs": list(self.outputs),
            "constraints": list(self.constraints),
            "edge_cases": list(self.edge_cases),
            "acceptance_criteria": list(self.acceptance_criteria),
            "assumptions": list(self.assumptions),
            "clarification_questions": list(self.clarification_questions),
        }
