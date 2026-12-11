"""Strict response parser and AST syntax checker for generated Python code."""

from __future__ import annotations

import ast

from pybuild.core.exceptions import CodeGenerationError

_ALLOWED_FENCE_OPENERS: frozenset[str] = frozenset({"```", "```python", "```py"})


def _extract_python_source(raw_response: str) -> str:
    """Extract Python source code from plain text or a single outer code fence.

    Rejects prose outside an outer Markdown fence, multiple code blocks, and
    empty responses while preserving internal indentation and line breaks.
    """
    if not isinstance(raw_response, str) or not raw_response.strip():
        raise CodeGenerationError(
            "Code generation response must be a non-empty string."
        )

    lines = raw_response.splitlines(keepends=True)

    # Trim only outer blank lines when checking for a single wrapping fence.
    first_non_empty = 0
    while first_non_empty < len(lines) and not lines[first_non_empty].strip():
        first_non_empty += 1

    last_non_empty = len(lines) - 1
    while last_non_empty >= 0 and not lines[last_non_empty].strip():
        last_non_empty -= 1

    has_any_fence_line = any(line.strip().startswith("```") for line in lines)
    if not has_any_fence_line:
        return raw_response

    first_line = lines[first_non_empty].strip().lower()
    last_line = lines[last_non_empty].strip()

    if first_line not in _ALLOWED_FENCE_OPENERS or last_line != "```":
        raise CodeGenerationError(
            "Code generation response contains prose or unsupported Markdown "
            "fencing around the Python code."
        )

    if last_non_empty <= first_non_empty + 1:
        raise CodeGenerationError(
            "Code generation response code fence does not contain Python source code."
        )

    inner_lines = lines[first_non_empty + 1 : last_non_empty]
    if any(line.strip().startswith("```") for line in inner_lines):
        raise CodeGenerationError(
            "Code generation response must contain at most one outer code block."
        )

    extracted = "".join(inner_lines)
    if not extracted.strip():
        raise CodeGenerationError(
            "Code generation response code fence is empty."
        )
    return extracted


def validate_python_syntax(source_code: str) -> None:
    """Validate Python syntax using ``ast.parse()`` without executing code.

    Note:
        Successful syntax parsing verifies only grammatical validity under
        Python's AST parser; it does not prove semantic correctness, edge-case
        handling, or security.
    """
    try:
        ast.parse(source_code)
    except SyntaxError as exc:
        line_info = f"line {exc.lineno}" if exc.lineno is not None else "unknown line"
        offset_info = (
            f", column {exc.offset}" if exc.offset is not None else ""
        )
        raise CodeGenerationError(
            f"Generated Python code failed AST syntax check at {line_info}"
            f"{offset_info}: {exc.msg}."
        ) from exc


def parse_generated_code(
    raw_response: str,
    *,
    validate_syntax: bool = True,
) -> str:
    """Parse and optionally syntax-check generated Python code from an LLM response.

    Args:
        raw_response: Raw text returned by an ``LLMProvider``.
        validate_syntax: When ``True`` (default), parse the extracted code using
            ``ast.parse()`` to reject syntax errors without executing the code.

    Returns:
        Extracted Python source code with indentation and line breaks preserved.

    Raises:
        CodeGenerationError: If the response is empty, mixes prose outside a
            single outer Python code fence, or fails ``ast.parse()`` syntax check.
    """
    source_code = _extract_python_source(raw_response)
    if validate_syntax:
        validate_python_syntax(source_code)
    return source_code
