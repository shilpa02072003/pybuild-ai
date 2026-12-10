"""Tests for central configuration loading and validation."""

import os
from pathlib import Path

import pytest

from pybuild.core.config import load_env_file, load_settings, parse_env_file
from pybuild.core.exceptions import ConfigurationError


def test_load_settings_defaults(tmp_path: Path) -> None:
    """Default configuration values should load cleanly with an empty environment."""
    settings = load_settings(environ={}, project_root=tmp_path)

    assert settings.app_name == "PyBuild AI"
    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.project_root == tmp_path.resolve()
    assert settings.output_dir == (tmp_path / "output").resolve()
    assert settings.knowledge_base_dir == (tmp_path / "knowledge_base" / "python").resolve()
    assert settings.llm_provider == "mock"
    assert settings.llm_model is None
    assert settings.llm_api_key is None
    assert settings.llm_timeout_seconds == 30
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.allow_code_execution is False


def test_load_settings_from_environ(tmp_path: Path) -> None:
    """Configuration should read and normalize values from environment variables."""
    custom_output = tmp_path / "custom_out"
    env = {
        "PYBUILD_APP_NAME": "PyBuild Custom",
        "PYBUILD_ENV": "PRODUCTION",
        "PYBUILD_LOG_LEVEL": "debug",
        "PYBUILD_OUTPUT_DIR": str(custom_output),
        "PYBUILD_KNOWLEDGE_BASE_DIR": "kb/py",
        "PYBUILD_LLM_PROVIDER": "openai",
        "PYBUILD_LLM_MODEL": "gpt-4o-mini",
        "PYBUILD_LLM_API_KEY": "test-secret-placeholder",
        "PYBUILD_LLM_TIMEOUT_SECONDS": "45",
        "PYBUILD_OLLAMA_BASE_URL": "http://127.0.0.1:11434/",
        "PYBUILD_ALLOW_CODE_EXECUTION": "false",
    }

    settings = load_settings(environ=env, project_root=tmp_path)

    assert settings.app_name == "PyBuild Custom"
    assert settings.environment == "production"
    assert settings.log_level == "DEBUG"
    assert settings.output_dir == custom_output
    assert settings.knowledge_base_dir == (tmp_path / "kb" / "py").resolve()
    assert settings.llm_provider == "openai"
    assert settings.llm_model == "gpt-4o-mini"
    assert settings.llm_api_key == "test-secret-placeholder"
    assert settings.llm_timeout_seconds == 45
    assert settings.ollama_base_url == "http://127.0.0.1:11434"
    assert settings.allow_code_execution is False


def test_settings_repr_hides_api_key(tmp_path: Path) -> None:
    """API keys must not appear in ``repr(settings)``."""
    settings = load_settings(
        environ={"PYBUILD_LLM_API_KEY": "super-secret-token"},
        project_root=tmp_path,
    )

    assert "super-secret-token" not in repr(settings)


def test_parse_env_file_and_precedence(tmp_path: Path) -> None:
    """Explicit environ values should take precedence over ``.env`` file values."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# Comment line\n"
        'PYBUILD_APP_NAME="From File"\n'
        "PYBUILD_ENV='testing'\n"
        "export PYBUILD_LOG_LEVEL=warning\n"
        "PYBUILD_LLM_TIMEOUT_SECONDS=60\n",
        encoding="utf-8",
    )

    parsed = parse_env_file(env_file)
    assert parsed["PYBUILD_APP_NAME"] == "From File"
    assert parsed["PYBUILD_ENV"] == "testing"
    assert parsed["PYBUILD_LOG_LEVEL"] == "warning"

    settings = load_settings(
        env_file=env_file,
        environ={"PYBUILD_ENV": "development"},
        project_root=tmp_path,
    )
    assert settings.app_name == "From File"
    assert settings.environment == "development"
    assert settings.log_level == "WARNING"
    assert settings.llm_timeout_seconds == 60


def test_load_env_file_does_not_override_existing_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``load_env_file`` should preserve existing OS environment variables unless forced."""
    env_file = tmp_path / ".env"
    env_file.write_text("PYBUILD_TEST_KEY=from_file\n", encoding="utf-8")
    monkeypatch.setenv("PYBUILD_TEST_KEY", "from_os")

    load_env_file(env_file, override=False)
    assert os.environ["PYBUILD_TEST_KEY"] == "from_os"

    load_env_file(env_file, override=True)
    assert os.environ["PYBUILD_TEST_KEY"] == "from_file"


@pytest.mark.parametrize(
    ("env_overrides", "expected_fragment"),
    [
        ({"PYBUILD_APP_NAME": "   "}, "PYBUILD_APP_NAME"),
        ({"PYBUILD_ENV": "staging"}, "PYBUILD_ENV"),
        ({"PYBUILD_LOG_LEVEL": "TRACE"}, "PYBUILD_LOG_LEVEL"),
        ({"PYBUILD_OUTPUT_DIR": "  "}, "PYBUILD_OUTPUT_DIR"),
        ({"PYBUILD_KNOWLEDGE_BASE_DIR": ""}, "PYBUILD_KNOWLEDGE_BASE_DIR"),
        ({"PYBUILD_LLM_TIMEOUT_SECONDS": "abc"}, "PYBUILD_LLM_TIMEOUT_SECONDS"),
        ({"PYBUILD_LLM_TIMEOUT_SECONDS": "0"}, "PYBUILD_LLM_TIMEOUT_SECONDS"),
        ({"PYBUILD_ALLOW_CODE_EXECUTION": "maybe"}, "PYBUILD_ALLOW_CODE_EXECUTION"),
        ({"PYBUILD_LLM_PROVIDER": "   "}, "PYBUILD_LLM_PROVIDER"),
        ({"PYBUILD_LLM_PROVIDER": "invalid provider!"}, "PYBUILD_LLM_PROVIDER"),
        ({"PYBUILD_OLLAMA_BASE_URL": "   "}, "PYBUILD_OLLAMA_BASE_URL"),
        ({"PYBUILD_OLLAMA_BASE_URL": "ftp://localhost:11434"}, "PYBUILD_OLLAMA_BASE_URL"),
    ],
)
def test_load_settings_validation_errors(
    tmp_path: Path,
    env_overrides: dict[str, str],
    expected_fragment: str,
) -> None:
    """Invalid configuration values should raise ``ConfigurationError`` clearly."""
    with pytest.raises(ConfigurationError, match=expected_fragment):
        load_settings(environ=env_overrides, project_root=tmp_path)


def test_load_settings_missing_explicit_env_file(tmp_path: Path) -> None:
    """Passing a missing explicit ``env_file`` should raise ``ConfigurationError``."""
    missing = tmp_path / "does_not_exist.env"
    with pytest.raises(ConfigurationError, match="Environment file not found"):
        load_settings(env_file=missing, environ={}, project_root=tmp_path)
