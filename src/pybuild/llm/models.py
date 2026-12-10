"""Provider-independent data models for LLM requests and responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from pybuild.core.exceptions import LLMValidationError

VALID_MESSAGE_ROLES: frozenset[str] = frozenset({"system", "user", "assistant"})


@dataclass(frozen=True)
class Message:
    """Immutable chat message exchanged with an LLM provider.

    Attributes:
        role: Speaker role; must be one of ``system``, ``user``, or ``assistant``.
        content: Non-empty text content of the message.
    """

    role: str
    content: str

    def __post_init__(self) -> None:
        if not isinstance(self.role, str):
            raise LLMValidationError(
                f"Message role must be a string, got {type(self.role).__name__}."
            )
        normalized_role = self.role.strip().lower()
        if normalized_role not in VALID_MESSAGE_ROLES:
            allowed = ", ".join(sorted(VALID_MESSAGE_ROLES))
            raise LLMValidationError(
                f"Unsupported message role: {self.role!r}. Must be one of: {allowed}."
            )
        object.__setattr__(self, "role", normalized_role)

        if not isinstance(self.content, str):
            raise LLMValidationError(
                f"Message content must be a string, got {type(self.content).__name__}."
            )
        if not self.content.strip():
            raise LLMValidationError("Message content must not be empty.")


@dataclass(frozen=True)
class LLMResponse:
    """Immutable response returned by an LLM provider.

    Attributes:
        content: Generated response text.
        provider: Identifier of the provider that produced the response.
        model: Identifier of the model used to generate the response.
        metadata: Optional extensible provider metadata.
    """

    content: str
    provider: str
    model: str
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.content, str):
            raise LLMValidationError(
                f"Response content must be a string, got {type(self.content).__name__}."
            )
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise LLMValidationError("Response provider must be a non-empty string.")
        if not isinstance(self.model, str) or not self.model.strip():
            raise LLMValidationError("Response model must be a non-empty string.")
        if not isinstance(self.metadata, Mapping):
            raise LLMValidationError(
                f"Response metadata must be a mapping, got {type(self.metadata).__name__}."
            )
        object.__setattr__(self, "provider", self.provider.strip())
        object.__setattr__(self, "model", self.model.strip())
        object.__setattr__(self, "metadata", dict(self.metadata))
