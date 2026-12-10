"""Abstract LLM provider interface for PyBuild AI."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from pybuild.core.exceptions import LLMValidationError
from pybuild.llm.models import LLMResponse, Message


class LLMProvider(ABC):
    """Abstract base class defining a vendor-neutral LLM provider contract.

    Concrete implementations translate standard ``Message`` sequences into
    provider-specific requests and return normalized ``LLMResponse`` instances.
    """

    @staticmethod
    def validate_messages(messages: Sequence[Message]) -> tuple[Message, ...]:
        """Validate that ``messages`` is a non-empty sequence of ``Message`` objects.

        Args:
            messages: Ordered sequence of conversation messages.

        Returns:
            Validated tuple of ``Message`` instances.

        Raises:
            LLMValidationError: If ``messages`` is not a valid sequence, is empty,
                or contains elements that are not ``Message`` instances.
        """
        if not isinstance(messages, Sequence) or isinstance(
            messages, (str, bytes, bytearray)
        ):
            raise LLMValidationError(
                "Messages must be a sequence of Message instances."
            )

        if len(messages) == 0:
            raise LLMValidationError("Messages collection must not be empty.")

        validated: list[Message] = []
        for index, message in enumerate(messages):
            if not isinstance(message, Message):
                raise LLMValidationError(
                    f"Message at index {index} must be a Message instance, "
                    f"got {type(message).__name__}."
                )
            validated.append(message)

        return tuple(validated)

    @abstractmethod
    def generate(self, messages: Sequence[Message]) -> LLMResponse:
        """Generate a response from the provider for the given conversation messages.

        Args:
            messages: Non-empty sequence of ``Message`` objects representing the
                prompt or conversation history.

        Returns:
            Normalized ``LLMResponse`` containing the generated text and metadata.

        Raises:
            LLMValidationError: If ``messages`` is empty or contains invalid items.
        """
