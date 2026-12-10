"""Requirement Analyzer agent for converting natural-language requests into specs."""

from __future__ import annotations

import logging

from pybuild.agents.models import RequirementAnalysis
from pybuild.agents.parsers import parse_requirement_analysis
from pybuild.agents.prompts import build_requirement_analysis_messages
from pybuild.core.exceptions import RequirementAnalysisError
from pybuild.llm.base import LLMProvider
from pybuild.llm.models import LLMResponse

logger = logging.getLogger(__name__)


class RequirementAnalyzer:
    """Analyzes natural-language Python programming requests using an ``LLMProvider``.

    Accepts any concrete ``LLMProvider`` via dependency injection, builds structured
    requirement-analysis messages, invokes ``provider.generate()``, and parses the
    resulting JSON into a validated ``RequirementAnalysis`` instance.
    """

    def __init__(self, provider: LLMProvider) -> None:
        if not isinstance(provider, LLMProvider):
            raise RequirementAnalysisError(
                "RequirementAnalyzer requires an LLMProvider instance, "
                f"got {type(provider).__name__}."
            )
        self.provider: LLMProvider = provider

    def analyze(self, user_request: str) -> RequirementAnalysis:
        """Analyze a natural-language programming request into a structured spec.

        Args:
            user_request: Natural-language description of the desired Python code.

        Returns:
            Validated ``RequirementAnalysis`` specification.

        Raises:
            RequirementAnalysisError: If ``user_request`` is empty/invalid, if the
                provider returns an empty/invalid response object, or if parsing/schema
                validation fails.
            LLMError: Propagated from ``provider.generate()`` on provider, network,
                or response transport failures.
        """
        messages = build_requirement_analysis_messages(user_request)
        logger.debug("Sending requirement analysis prompt (%d messages).", len(messages))

        response = self.provider.generate(messages)
        if not isinstance(response, LLMResponse):
            raise RequirementAnalysisError(
                "LLM provider returned an invalid response object: "
                f"expected LLMResponse, got {type(response).__name__}."
            )
        if not isinstance(response.content, str) or not response.content.strip():
            raise RequirementAnalysisError(
                "LLM provider returned an empty requirement analysis response."
            )

        analysis = parse_requirement_analysis(response.content)
        logger.info(
            "Requirement analysis completed via provider=%s model=%s.",
            response.provider,
            response.model,
        )
        return analysis
