"""Code Generator agent for producing Python source code from requirements."""

from __future__ import annotations

import logging

from pybuild.agents.code_parser import parse_generated_code
from pybuild.agents.code_prompts import build_code_generation_messages
from pybuild.agents.models import CodeGenerationResult, RequirementAnalysis
from pybuild.core.exceptions import CodeGenerationError
from pybuild.llm.base import LLMProvider
from pybuild.llm.models import LLMResponse

logger = logging.getLogger(__name__)


class CodeGenerator:
    """Generates Python source code from a validated ``RequirementAnalysis``.

    Accepts any concrete ``LLMProvider`` via dependency injection, formats the
    structured requirement specification into messages, invokes
    ``provider.generate()``, and parses the resulting Python code without
    executing it.
    """

    def __init__(self, provider: LLMProvider) -> None:
        if not isinstance(provider, LLMProvider):
            raise CodeGenerationError(
                "CodeGenerator requires an LLMProvider instance, "
                f"got {type(provider).__name__}."
            )
        self.provider: LLMProvider = provider

    def generate(
        self,
        analysis: RequirementAnalysis,
        *,
        allow_unresolved_questions: bool = False,
        validate_syntax: bool = True,
    ) -> CodeGenerationResult:
        """Generate Python code from a structured ``RequirementAnalysis``.

        Args:
            analysis: Validated ``RequirementAnalysis`` specification.
            allow_unresolved_questions: When ``False`` (default), generation is
                rejected if ``analysis.clarification_questions`` is non-empty.
            validate_syntax: When ``True`` (default), parse extracted code with
                ``ast.parse()`` to reject syntax errors without executing code.

        Returns:
            Validated ``CodeGenerationResult`` containing generated Python code.

        Raises:
            CodeGenerationError: If ``analysis`` is invalid, has unresolved
                clarification questions (unless explicitly allowed), if the
                provider returns an empty/invalid response, or if parsing/syntax
                validation fails.
            LLMError: Propagated from ``provider.generate()`` on provider,
                network, or transport failures.
        """
        if not isinstance(analysis, RequirementAnalysis):
            raise CodeGenerationError(
                "CodeGenerator requires a RequirementAnalysis instance, "
                f"got {type(analysis).__name__}."
            )

        if analysis.clarification_questions and not allow_unresolved_questions:
            joined = "; ".join(analysis.clarification_questions)
            raise CodeGenerationError(
                "Cannot generate code while clarification questions remain "
                f"unresolved: {joined}"
            )

        messages = build_code_generation_messages(analysis)
        logger.debug("Sending code generation prompt (%d messages).", len(messages))

        response = self.provider.generate(messages)
        if not isinstance(response, LLMResponse):
            raise CodeGenerationError(
                "LLM provider returned an invalid response object: "
                f"expected LLMResponse, got {type(response).__name__}."
            )
        if not isinstance(response.content, str) or not response.content.strip():
            raise CodeGenerationError(
                "LLM provider returned an empty code generation response."
            )

        source_code = parse_generated_code(
            response.content,
            validate_syntax=validate_syntax,
        )

        notes: list[str] = [
            f"Generated via provider '{response.provider}' using model '{response.model}'."
        ]
        if validate_syntax:
            notes.append(
                "Syntax checked with Python ast.parse() only; functional "
                "correctness, tests, and security are not verified."
            )
        else:
            notes.append("AST syntax check was skipped (validate_syntax=False).")

        if analysis.clarification_questions:
            joined = "; ".join(analysis.clarification_questions)
            notes.append(
                f"Generated with unresolved clarification questions: {joined}"
            )

        logger.info(
            "Code generation completed via provider=%s model=%s.",
            response.provider,
            response.model,
        )
        return CodeGenerationResult(
            source_code=source_code,
            language="python",
            generation_notes=notes,
            assumptions=list(analysis.assumptions),
        )
