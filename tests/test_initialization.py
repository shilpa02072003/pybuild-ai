"""Tests for package imports and Milestone 1 project initialization."""

import importlib
from pathlib import Path

import pytest

from app.main import initialize_application, main
import pybuild


@pytest.mark.parametrize(
    "module_name",
    [
        "pybuild",
        "pybuild.core",
        "pybuild.core.config",
        "pybuild.core.exceptions",
        "pybuild.llm",
        "pybuild.agents",
        "pybuild.knowledge",
        "pybuild.validation",
        "pybuild.workflow",
        "app",
        "app.main",
    ],
)
def test_foundation_modules_are_importable(module_name: str) -> None:
    """All Milestone 1 packages and modules should import cleanly."""
    module = importlib.import_module(module_name)
    assert module is not None


def test_package_version_is_defined() -> None:
    """The top-level package should expose a version string."""
    assert isinstance(pybuild.__version__, str)
    assert pybuild.__version__


def test_initialize_application_creates_directories(tmp_path: Path) -> None:
    """Application initialization should create output and knowledge base directories."""
    settings = initialize_application(
        environ={
            "PYBUILD_ENV": "testing",
            "PYBUILD_OUTPUT_DIR": "runtime_output",
            "PYBUILD_KNOWLEDGE_BASE_DIR": "kb/python",
        },
        project_root=tmp_path,
    )

    assert settings.output_dir.is_dir()
    assert settings.knowledge_base_dir.is_dir()
    assert settings.allow_code_execution is False


def test_main_returns_zero_on_valid_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI entrypoint should exit with 0 when initialized with valid configuration."""
    monkeypatch.setenv("PYBUILD_ENV", "testing")
    monkeypatch.setenv("PYBUILD_OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("PYBUILD_KNOWLEDGE_BASE_DIR", str(tmp_path / "kb"))

    exit_code = main()
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Milestone 1 Foundation" in captured.out
    assert (tmp_path / "out").is_dir()
    assert (tmp_path / "kb").is_dir()


def test_main_returns_nonzero_on_invalid_config(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI entrypoint should exit with 1 and print an error on invalid config."""
    monkeypatch.setenv("PYBUILD_ENV", "invalid_env")

    exit_code = main()
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "Initialization error" in captured.err
