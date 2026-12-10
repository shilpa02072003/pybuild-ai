"""Tests for Milestone 2A LLM provider architecture, models, and factory."""

from collections.abc import Sequence
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from pybuild.core.config import load_settings
from pybuild.core.exceptions import (
    ConfigurationError,
    LLMValidationError,
    UnsupportedProviderError,
)
from pybuild.llm import (
    DEFAULT_MOCK_MODEL,
    LLMProvider,
    LLMResponse,
    Message,
    MockLLMProvider,
    create_llm_provider,
)


def test_message_creation_and_role_normalization() -> None:
    """Valid messages should normalize role casing/whitespace and remain immutable."""
    msg = Message(role="  User ", content="Write a function to add two numbers.")

    assert msg.role == "user"
    assert msg.content == "Write a function to add two numbers."

    with pytest.raises(FrozenInstanceError):
        msg.content = "Mutated"  # type: ignore[misc]


@pytest.mark.parametrize("role", ["system", "user", "assistant"])
def test_message_supports_standard_roles(role: str) -> None:
    """All standard conversation roles should be accepted."""
    msg = Message(role=role, content="Sample content")
    assert msg.role == role


@pytest.mark.parametrize(
    ("role", "content"),
    [
        ("tool", "Valid content"),
        ("", "Valid content"),
        ("   ", "Valid content"),
        ("user", ""),
        ("user", "   \n\t "),
        (123, "Valid content"),
        ("user", None),
    ],
)
def test_message_validation_rejects_invalid_inputs(role: object, content: object) -> None:
    """Invalid roles or empty/non-string content should raise LLMValidationError."""
    with pytest.raises(LLMValidationError):
        Message(role=role, content=content)  # type: ignore[arg-type]


def test_llm_response_creation_and_metadata() -> None:
    """LLMResponse should store text, provider/model identifiers, and metadata."""
    response = LLMResponse(
        content="def add(a, b): return a + b",
        provider="mock",
        model="mock-llm-v1",
        metadata={"mock": True, "tokens": 0},
    )

    assert response.content == "def add(a, b): return a + b"
    assert response.provider == "mock"
    assert response.model == "mock-llm-v1"
    assert response.metadata == {"mock": True, "tokens": 0}

    with pytest.raises(FrozenInstanceError):
        response.provider = "other"  # type: ignore[misc]


def test_llm_response_default_metadata_and_validation() -> None:
    """LLMResponse should default metadata to empty dict and validate required fields."""
    response = LLMResponse(content="hello", provider=" mock ", model=" mock-v1 ")
    assert response.provider == "mock"
    assert response.model == "mock-v1"
    assert response.metadata == {}

    with pytest.raises(LLMValidationError):
        LLMResponse(content="ok", provider="   ", model="mock-v1")

    with pytest.raises(LLMValidationError):
        LLMResponse(content="ok", provider="mock", model="")


def test_abstract_provider_cannot_be_instantiated() -> None:
    """LLMProvider is abstract and must not be instantiated directly."""
    with pytest.raises(TypeError, match="abstract"):
        LLMProvider()  # type: ignore[abstract]


def test_concrete_provider_must_implement_generate() -> None:
    """Subclasses omitting generate() cannot be instantiated; complete ones can."""

    class IncompleteProvider(LLMProvider):
        pass

    with pytest.raises(TypeError, match="generate"):
        IncompleteProvider()  # type: ignore[abstract]

    class DummyProvider(LLMProvider):
        def generate(self, messages: Sequence[Message]) -> LLMResponse:
            validated = self.validate_messages(messages)
            return LLMResponse(
                content=f"echo:{validated[-1].content}",
                provider="dummy",
                model="dummy-v1",
            )

    provider = DummyProvider()
    result = provider.generate([Message(role="user", content="ping")])
    assert result.content == "echo:ping"
    assert result.provider == "dummy"


def test_mock_provider_returns_deterministic_response_and_metadata() -> None:
    """MockLLMProvider should identify itself and produce deterministic responses."""
    provider = MockLLMProvider()
    messages = [
        Message(role="system", content="You are a Python assistant."),
        Message(role="user", content="Create a hello world function."),
    ]

    first = provider.generate(messages)
    second = provider.generate(messages)

    assert isinstance(first, LLMResponse)
    assert first == second
    assert first.provider == "mock"
    assert first.model == DEFAULT_MOCK_MODEL
    assert "Create a hello world function." in first.content
    assert first.metadata["mock"] is True
    assert first.metadata["inference"] is False
    assert first.metadata["message_count"] == 2
    assert first.metadata["last_role"] == "user"


@pytest.mark.parametrize(
    "invalid_messages",
    [
        [],
        (),
        None,
        "not a message list",
        b"bytes are not messages",
        ["plain string instead of Message"],
        [Message(role="user", content="ok"), 42],
    ],
)
def test_mock_provider_rejects_empty_or_invalid_messages(
    invalid_messages: object,
) -> None:
    """Empty or non-Message collections should raise LLMValidationError."""
    provider = MockLLMProvider()
    with pytest.raises(LLMValidationError):
        provider.generate(invalid_messages)  # type: ignore[arg-type]


def test_factory_creates_mock_provider_by_default(tmp_path: Path) -> None:
    """Factory should create MockLLMProvider when settings use default configuration."""
    settings = load_settings(environ={}, project_root=tmp_path)

    provider = create_llm_provider(settings)

    assert isinstance(provider, MockLLMProvider)
    assert provider.provider_name == "mock"
    assert provider.model == DEFAULT_MOCK_MODEL


def test_factory_respects_configured_provider_and_model(tmp_path: Path) -> None:
    """Factory should normalize provider selection and pass configured mock model."""
    settings = load_settings(
        environ={
            "PYBUILD_LLM_PROVIDER": "  MOCK ",
            "PYBUILD_LLM_MODEL": "mock-custom-v2",
        },
        project_root=tmp_path,
    )

    provider = create_llm_provider(settings)

    assert isinstance(provider, MockLLMProvider)
    assert provider.model == "mock-custom-v2"


def test_factory_rejects_unsupported_provider(tmp_path: Path) -> None:
    """Unsupported provider identifiers should raise UnsupportedProviderError."""
    settings = load_settings(
        environ={"PYBUILD_LLM_PROVIDER": "openai"},
        project_root=tmp_path,
    )

    with pytest.raises(UnsupportedProviderError, match="openai") as exc_info:
        create_llm_provider(settings)

    assert isinstance(exc_info.value, ConfigurationError)
    assert "Supported providers: mock" in str(exc_info.value)


def test_factory_validates_settings_argument() -> None:
    """Factory should reject non-Settings objects with ConfigurationError."""
    with pytest.raises(ConfigurationError, match="Expected Settings"):
        create_llm_provider("mock")  # type: ignore[arg-type]
