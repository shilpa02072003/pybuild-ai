"""Central configuration management for PyBuild AI.

Reads configuration from environment variables and optional ``.env`` files,
validates settings, and resolves project paths without hardcoding credentials.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
from typing import Mapping
from urllib.parse import urlparse

from pybuild.core.exceptions import ConfigurationError, InitializationError

VALID_ENVIRONMENTS: frozenset[str] = frozenset({"development", "testing", "production"})
VALID_LOG_LEVELS: frozenset[str] = frozenset(
    {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
)

_TRUE_VALUES: frozenset[str] = frozenset({"1", "true", "yes", "on"})
_FALSE_VALUES: frozenset[str] = frozenset({"0", "false", "no", "off"})
_PROVIDER_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
DEFAULT_LLM_PROVIDER = "mock"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"


def _default_project_root() -> Path:
    """Return the repository root inferred from this module's location."""
    return Path(__file__).resolve().parents[3]


def _parse_bool(raw_value: str, field_name: str) -> bool:
    """Parse a boolean environment variable strictly."""
    normalized = raw_value.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    raise ConfigurationError(
        f"Invalid boolean value for {field_name}: {raw_value!r}. "
        "Expected one of true/false, 1/0, yes/no, on/off."
    )


def _parse_positive_int(raw_value: str, field_name: str) -> int:
    """Parse a strictly positive integer environment variable."""
    try:
        parsed = int(raw_value.strip())
    except ValueError as exc:
        raise ConfigurationError(
            f"Invalid integer value for {field_name}: {raw_value!r}."
        ) from exc

    if parsed <= 0:
        raise ConfigurationError(
            f"{field_name} must be greater than 0, got {parsed}."
        )
    return parsed


def _optional_str(raw_value: str | None) -> str | None:
    """Normalize blank strings to ``None`` for optional settings."""
    if raw_value is None:
        return None
    stripped = raw_value.strip()
    return stripped if stripped else None


def _resolve_path(raw_path: str, project_root: Path, field_name: str) -> Path:
    """Resolve a configured directory path against the project root."""
    cleaned = raw_path.strip()
    if not cleaned:
        raise ConfigurationError(f"{field_name} must not be empty.")
    candidate = Path(cleaned)
    if candidate.is_absolute():
        return candidate
    return (project_root / candidate).resolve()


def _parse_http_url(raw_url: str, field_name: str) -> str:
    """Validate and normalize an HTTP/HTTPS base URL."""
    cleaned = raw_url.strip().rstrip("/")
    if not cleaned:
        raise ConfigurationError(f"{field_name} must not be empty.")
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigurationError(
            f"Invalid URL for {field_name}: {raw_url!r}. "
            "Expected an http:// or https:// URL with a host."
        )
    return cleaned


def parse_env_file(env_path: Path) -> dict[str, str]:
    """Parse key-value pairs from a ``.env`` file without modifying ``os.environ``.

    Args:
        env_path: Path to the ``.env`` file.

    Returns:
        Mapping of parsed environment variable names to string values.

    Raises:
        ConfigurationError: If the file cannot be read or contains malformed lines.
    """
    try:
        content = env_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigurationError(
            f"Unable to read environment file '{env_path}': {exc}"
        ) from exc

    parsed: dict[str, str] = {}
    for line_number, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("export "):
            line = line[len("export ") :].strip()

        if "=" not in line:
            raise ConfigurationError(
                f"Malformed line {line_number} in '{env_path}': missing '='."
            )

        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            raise ConfigurationError(
                f"Malformed line {line_number} in '{env_path}': empty variable name."
            )

        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]

        parsed[key] = value

    return parsed


def load_env_file(env_path: Path, override: bool = False) -> dict[str, str]:
    """Load variables from a ``.env`` file into ``os.environ``.

    Args:
        env_path: Path to the ``.env`` file.
        override: Whether to overwrite variables already present in ``os.environ``.

    Returns:
        Dictionary of variables parsed from the file.
    """
    parsed = parse_env_file(env_path)
    for key, value in parsed.items():
        if override or key not in os.environ:
            os.environ[key] = value
    return parsed


@dataclass(frozen=True)
class Settings:
    """Validated application configuration for PyBuild AI."""

    app_name: str
    environment: str
    log_level: str
    project_root: Path
    output_dir: Path
    knowledge_base_dir: Path
    llm_provider: str = DEFAULT_LLM_PROVIDER
    llm_model: str | None = None
    llm_api_key: str | None = field(default=None, repr=False)
    llm_timeout_seconds: int = 30
    ollama_base_url: str = DEFAULT_OLLAMA_BASE_URL
    allow_code_execution: bool = False


def load_settings(
    env_file: Path | None = None,
    environ: Mapping[str, str] | None = None,
    project_root: Path | None = None,
) -> Settings:
    """Load and validate ``Settings`` from environment variables.

    OS environment variables (or ``environ`` when supplied) take precedence over
    values defined in a ``.env`` file.

    Args:
        env_file: Optional explicit path to a ``.env`` file. When ``None``,
            ``<project_root>/.env`` is read if it exists.
        environ: Optional mapping used instead of ``os.environ`` (primarily for tests).
        project_root: Optional project root override.

    Returns:
        Validated ``Settings`` instance.

    Raises:
        ConfigurationError: If any setting is missing or invalid.
    """
    resolved_root = (project_root or _default_project_root()).resolve()

    file_values: dict[str, str] = {}
    if env_file is not None:
        if not env_file.is_file():
            raise ConfigurationError(f"Environment file not found: '{env_file}'.")
        file_values = parse_env_file(env_file)
    elif environ is None:
        default_env = resolved_root / ".env"
        if default_env.is_file():
            file_values = parse_env_file(default_env)

    base_env = os.environ if environ is None else environ
    merged_env: dict[str, str] = {**file_values, **dict(base_env)}

    app_name = merged_env.get("PYBUILD_APP_NAME", "PyBuild AI").strip()
    if not app_name:
        raise ConfigurationError("PYBUILD_APP_NAME must not be empty.")

    environment = merged_env.get("PYBUILD_ENV", "development").strip().lower()
    if environment not in VALID_ENVIRONMENTS:
        allowed = ", ".join(sorted(VALID_ENVIRONMENTS))
        raise ConfigurationError(
            f"Invalid PYBUILD_ENV: {environment!r}. Must be one of: {allowed}."
        )

    log_level = merged_env.get("PYBUILD_LOG_LEVEL", "INFO").strip().upper()
    if log_level not in VALID_LOG_LEVELS:
        allowed = ", ".join(sorted(VALID_LOG_LEVELS))
        raise ConfigurationError(
            f"Invalid PYBUILD_LOG_LEVEL: {log_level!r}. Must be one of: {allowed}."
        )

    output_dir = _resolve_path(
        merged_env.get("PYBUILD_OUTPUT_DIR", "output"),
        resolved_root,
        "PYBUILD_OUTPUT_DIR",
    )
    knowledge_base_dir = _resolve_path(
        merged_env.get("PYBUILD_KNOWLEDGE_BASE_DIR", "knowledge_base/python"),
        resolved_root,
        "PYBUILD_KNOWLEDGE_BASE_DIR",
    )

    raw_provider = merged_env.get("PYBUILD_LLM_PROVIDER", DEFAULT_LLM_PROVIDER)
    llm_provider = raw_provider.strip().lower()
    if not llm_provider:
        raise ConfigurationError("PYBUILD_LLM_PROVIDER must not be empty.")
    if not _PROVIDER_NAME_PATTERN.fullmatch(llm_provider):
        raise ConfigurationError(
            f"Invalid PYBUILD_LLM_PROVIDER: {raw_provider!r}. "
            "Use alphanumeric characters, '-' or '_'."
        )

    llm_model = _optional_str(merged_env.get("PYBUILD_LLM_MODEL"))
    llm_api_key = _optional_str(merged_env.get("PYBUILD_LLM_API_KEY"))

    llm_timeout_seconds = _parse_positive_int(
        merged_env.get("PYBUILD_LLM_TIMEOUT_SECONDS", "30"),
        "PYBUILD_LLM_TIMEOUT_SECONDS",
    )
    ollama_base_url = _parse_http_url(
        merged_env.get("PYBUILD_OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL),
        "PYBUILD_OLLAMA_BASE_URL",
    )
    allow_code_execution = _parse_bool(
        merged_env.get("PYBUILD_ALLOW_CODE_EXECUTION", "false"),
        "PYBUILD_ALLOW_CODE_EXECUTION",
    )

    return Settings(
        app_name=app_name,
        environment=environment,
        log_level=log_level,
        project_root=resolved_root,
        output_dir=output_dir,
        knowledge_base_dir=knowledge_base_dir,
        llm_provider=llm_provider,
        llm_model=llm_model,
        llm_api_key=llm_api_key,
        llm_timeout_seconds=llm_timeout_seconds,
        ollama_base_url=ollama_base_url,
        allow_code_execution=allow_code_execution,
    )


def ensure_project_directories(settings: Settings) -> None:
    """Create required runtime directories if they do not already exist.

    Args:
        settings: Loaded application settings.

    Raises:
        InitializationError: If any directory cannot be created.
    """
    for directory in (settings.output_dir, settings.knowledge_base_dir):
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise InitializationError(
                f"Failed to initialize directory '{directory}': {exc}"
            ) from exc
