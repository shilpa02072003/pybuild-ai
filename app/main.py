"""Application entry point for PyBuild AI (Milestone 1 foundation)."""

from __future__ import annotations

import logging
from pathlib import Path
import sys
from typing import Mapping


def _ensure_src_on_path() -> None:
    """Add ``src/`` to ``sys.path`` when running directly without package install."""
    project_root = Path(__file__).resolve().parents[1]
    src_dir = str(project_root / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


_ensure_src_on_path()

from pybuild import (  # noqa: E402
    PyBuildError,
    Settings,
    __version__,
    ensure_project_directories,
    load_settings,
)

logger = logging.getLogger(__name__)


def configure_logging(log_level: str) -> None:
    """Configure application-wide logging."""
    level = getattr(logging, log_level, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        force=True,
    )


def initialize_application(
    env_file: Path | None = None,
    environ: Mapping[str, str] | None = None,
    project_root: Path | None = None,
) -> Settings:
    """Load configuration, configure logging, and initialize runtime directories.

    Args:
        env_file: Optional path to a ``.env`` file.
        environ: Optional environment variable mapping override.
        project_root: Optional project root override.

    Returns:
        Validated ``Settings`` object for the initialized application.
    """
    settings = load_settings(
        env_file=env_file,
        environ=environ,
        project_root=project_root,
    )
    configure_logging(settings.log_level)
    ensure_project_directories(settings)
    logger.info(
        "Initialized %s v%s (env=%s, code_execution=%s)",
        settings.app_name,
        __version__,
        settings.environment,
        settings.allow_code_execution,
    )
    return settings


def main() -> int:
    """Run the Milestone 1 foundation initialization check."""
    try:
        settings = initialize_application()
    except PyBuildError as exc:
        print(f"Initialization error: {exc}", file=sys.stderr)
        return 1

    print(f"{settings.app_name} v{__version__} initialized (Milestone 1 Foundation).")
    print(f"Environment: {settings.environment}")
    print(f"Output directory: {settings.output_dir}")
    print(f"Knowledge base directory: {settings.knowledge_base_dir}")
    print(f"Code execution enabled: {settings.allow_code_execution}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
