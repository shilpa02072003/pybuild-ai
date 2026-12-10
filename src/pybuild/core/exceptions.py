"""Core exceptions for PyBuild AI."""


class PyBuildError(Exception):
    """Base exception for all PyBuild AI errors."""


class ConfigurationError(PyBuildError):
    """Raised when application configuration or environment variables are invalid."""


class InitializationError(PyBuildError):
    """Raised when application or directory initialization fails."""


class LLMError(PyBuildError):
    """Base exception for LLM provider and request/response errors."""


class LLMValidationError(LLMError, ValueError):
    """Raised when LLM messages or model inputs are invalid."""


class UnsupportedProviderError(LLMError, ConfigurationError):
    """Raised when a configured LLM provider is not supported."""
