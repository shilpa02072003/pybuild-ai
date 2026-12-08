"""Pytest configuration ensuring project root and ``src/`` are importable."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"

for path_str in (str(SRC_DIR), str(PROJECT_ROOT)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)
