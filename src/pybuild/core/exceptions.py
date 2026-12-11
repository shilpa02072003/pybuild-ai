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


class LLMConnectionError(LLMError):
    """Raised when connecting to or waiting on an LLM provider fails."""


class LLMResponseError(LLMError):
    """Raised when an LLM provider returns an HTTP, JSON, or format error."""


class AgentError(PyBuildError):
    """Base exception for PyBuild AI agent errors."""


class RequirementAnalysisError(AgentError, ValueError):
    """Raised when requirement analysis input, output, or schema parsing is invalid."""


class CodeGenerationError(AgentError, ValueError):
    """Raised when code generation input, output, or syntax parsing is invalid."""
