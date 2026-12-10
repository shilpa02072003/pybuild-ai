"""Deterministic mock LLM provider for offline development and testing."""

from __future__ import annotations

from collections.abc import Sequence

from pybuild.core.exceptions import LLMValidationError
from pybuild.llm.base import LLMProvider
from pybuild.llm.models import LLMResponse, Message

DEFAULT_MOCK_MODEL = "mock-llm-v1"


class MockLLMProvider(LLMProvider):
    """Deterministic mock implementation of ``LLMProvider``.

    This provider echoes structured summary details about the supplied messages
    without calling any external API or performing real AI inference.
    """

    provider_name: str = "mock"

    def __init__(self, model: str = DEFAULT_MOCK_MODEL) -> None:
        if not isinstance(model, str) or not model.strip():
            raise LLMValidationError("Mock model identifier must be a non-empty string.")
        self.model: str = model.strip()

    def generate(self, messages: Sequence[Message]) -> LLMResponse:
        """Return a deterministic mock response for the supplied messages.

        Args:
            messages: Non-empty sequence of ``Message`` objects.

        Returns:
            ``LLMResponse`` with deterministic mock content and metadata.

        Raises:
            LLMValidationError: If ``messages`` is empty or invalid.
        """
        validated = self.validate_messages(messages)
        last_message = validated[-1]

        response_content = (
            f"[MOCK RESPONSE | provider={self.provider_name} | model={self.model}] "
            f"Received {len(validated)} message(s). "
            f"Last ({last_message.role}): {last_message.content}"
        )

        return LLMResponse(
            content=response_content,
            provider=self.provider_name,
            model=self.model,
            metadata={
                "mock": True,
                "inference": False,
                "message_count": len(validated),
                "last_role": last_message.role,
            },
        )
