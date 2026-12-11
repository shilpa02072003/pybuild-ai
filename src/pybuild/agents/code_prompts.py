"""Prompt templates and message builders for Python code generation."""

from __future__ import annotations

from pybuild.agents.models import RequirementAnalysis
from pybuild.core.exceptions import CodeGenerationError
from pybuild.llm.models import Message

CODE_GENERATOR_SYSTEM_PROMPT = """\
You are a senior Python software engineer.
Your task is to generate clean, readable, maintainable Python source code that satisfies the provided structured requirement specification.

Rules you MUST follow:
1. Return ONLY valid Python source code. Do NOT include prose, explanations, introductions, or commentary outside the Python code.
2. Satisfy all supplied functional requirements, inputs, outputs, constraints, edge cases, and acceptance criteria.
3. Use clear, descriptive function/class names and Python type hints where appropriate.
4. Include concise, useful docstrings for public functions and classes.
5. Prefer Python standard library functionality and avoid unnecessary external dependencies.
6. Do NOT invent unsupported requirements or silent behavior beyond the specification and stated assumptions.
7. If clarification questions are present, do not pretend ambiguities do not exist; follow the explicit assumptions and raise or document only what is warranted inside the code's docstrings/errors as appropriate.
"""


def _format_section(title: str, items: list[str]) -> str:
    """Format a list field from ``RequirementAnalysis`` for prompt inclusion."""
    if not items:
        return f"{title}:\n- (none)"
    bullets = "\n".join(f"- {item}" for item in items)
    return f"{title}:\n{bullets}"


def build_code_user_prompt(analysis: RequirementAnalysis) -> str:
    """Format all fields of a ``RequirementAnalysis`` into a code-generation prompt."""
    if not isinstance(analysis, RequirementAnalysis):
        raise CodeGenerationError(
            "analysis must be a RequirementAnalysis instance, "
            f"got {type(analysis).__name__}."
        )

    sections = [
        f"Problem Summary:\n{analysis.problem_summary}",
        _format_section("Functional Requirements", analysis.functional_requirements),
        _format_section("Inputs", analysis.inputs),
        _format_section("Outputs", analysis.outputs),
        _format_section("Constraints", analysis.constraints),
        _format_section("Edge Cases", analysis.edge_cases),
        _format_section("Acceptance Criteria", analysis.acceptance_criteria),
        _format_section("Assumptions", analysis.assumptions),
        _format_section("Clarification Questions", analysis.clarification_questions),
    ]
    body = "\n\n".join(sections)
    return (
        "Generate Python source code implementing the following requirement "
        "specification. Return only Python source code:\n\n"
        f"{body}"
    )


def build_code_generation_messages(analysis: RequirementAnalysis) -> list[Message]:
    """Construct system and user ``Message`` objects for code generation."""
    return [
        Message(role="system", content=CODE_GENERATOR_SYSTEM_PROMPT),
        Message(role="user", content=build_code_user_prompt(analysis)),
    ]
