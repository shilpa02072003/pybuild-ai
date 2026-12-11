"""Structured data models for requirement analysis and code generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pybuild.core.exceptions import (
    AgentError,
    CodeGenerationError,
    RequirementAnalysisError,
)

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


def _validate_string_list(
    value: object,
    field_name: str,
    error_cls: type[AgentError] = RequirementAnalysisError,
) -> list[str]:
    """Validate that ``value`` is a list of non-empty strings and return a copy."""
    if not isinstance(value, list):
        raise error_cls(
            f"Field '{field_name}' must be a list of strings, "
            f"got {type(value).__name__}."
        )

    cleaned: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise error_cls(
                f"Field '{field_name}' item at index {index} must be a string, "
                f"got {type(item).__name__}."
            )
        stripped = item.strip()
        if not stripped:
            raise error_cls(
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


@dataclass
class CodeGenerationResult:
    """Validated result produced by the CodeGenerator agent.

    Attributes:
        source_code: Generated Python source code with indentation preserved.
        language: Target programming language identifier (defaults to ``python``).
        generation_notes: Factual notes describing generation and syntax-check scope.
        assumptions: Assumptions carried forward from requirement analysis.
    """

    source_code: str
    language: str = "python"
    generation_notes: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.source_code, str) or not self.source_code.strip():
            raise CodeGenerationError(
                "Field 'source_code' must be a non-empty string."
            )

        if not isinstance(self.language, str) or not self.language.strip():
            raise CodeGenerationError(
                "Field 'language' must be a non-empty string."
            )
        self.language = self.language.strip().lower()

        self.generation_notes = _validate_string_list(
            self.generation_notes,
            "generation_notes",
            error_cls=CodeGenerationError,
        )
        self.assumptions = _validate_string_list(
            self.assumptions,
            "assumptions",
            error_cls=CodeGenerationError,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the code generation result into a plain dictionary."""
        return {
            "source_code": self.source_code,
            "language": self.language,
            "generation_notes": list(self.generation_notes),
            "assumptions": list(self.assumptions),
        }
