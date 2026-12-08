"""Core exceptions for PyBuild AI."""


class PyBuildError(Exception):
    """Base exception for all PyBuild AI errors."""


class ConfigurationError(PyBuildError):
    """Raised when application configuration or environment variables are invalid."""


class InitializationError(PyBuildError):
    """Raised when application or directory initialization fails."""
