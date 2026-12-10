"""Factory for constructing configured LLM provider instances."""

from __future__ import annotations

from collections.abc import Callable

from pybuild.core.config import Settings
from pybuild.core.exceptions import ConfigurationError, UnsupportedProviderError
from pybuild.llm.base import LLMProvider
from pybuild.llm.mock_provider import DEFAULT_MOCK_MODEL, MockLLMProvider
from pybuild.llm.ollama_provider import DEFAULT_OLLAMA_MODEL, OllamaProvider

ProviderBuilder = Callable[[Settings], LLMProvider]


def _build_mock_provider(settings: Settings) -> LLMProvider:
    """Instantiate ``MockLLMProvider`` using optional model override from settings."""
    model = settings.llm_model or DEFAULT_MOCK_MODEL
    return MockLLMProvider(model=model)


def _build_ollama_provider(settings: Settings) -> LLMProvider:
    """Instantiate ``OllamaProvider`` from configured model, base URL, and timeout."""
    model = settings.llm_model or DEFAULT_OLLAMA_MODEL
    return OllamaProvider(
        model=model,
        base_url=settings.ollama_base_url,
        timeout_seconds=settings.llm_timeout_seconds,
    )


_PROVIDER_REGISTRY: dict[str, ProviderBuilder] = {
    "mock": _build_mock_provider,
    "ollama": _build_ollama_provider,
}

SUPPORTED_PROVIDERS: frozenset[str] = frozenset(_PROVIDER_REGISTRY.keys())


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Create an ``LLMProvider`` instance from application settings.

    Args:
        settings: Validated application settings specifying ``llm_provider``.

    Returns:
        Concrete ``LLMProvider`` implementation matching the configured provider.

    Raises:
        ConfigurationError: If ``settings`` is not a ``Settings`` instance.
        UnsupportedProviderError: If the configured provider is not supported.
    """
    if not isinstance(settings, Settings):
        raise ConfigurationError(
            f"Expected Settings instance, got {type(settings).__name__}."
        )

    provider_name = settings.llm_provider.strip().lower()
    builder = _PROVIDER_REGISTRY.get(provider_name)
    if builder is None:
        supported = ", ".join(sorted(SUPPORTED_PROVIDERS))
        raise UnsupportedProviderError(
            f"Unsupported LLM provider: {settings.llm_provider!r}. "
            f"Supported providers: {supported}."
        )

    return builder(settings)
