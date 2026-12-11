"""Tests for Milestone 4 Code Generator, prompts, parser, and result model."""

from __future__ import annotations

from collections.abc import Sequence
import json
from pathlib import Path
from typing import Any
import urllib.request

import pytest

from pybuild.agents import (
    CODE_GENERATOR_SYSTEM_PROMPT,
    CodeGenerationResult,
    CodeGenerator,
    RequirementAnalysis,
    RequirementAnalyzer,
    build_code_generation_messages,
    build_code_user_prompt,
    parse_generated_code,
)
from pybuild.core.config import load_settings
from pybuild.core.exceptions import (
    AgentError,
    CodeGenerationError,
    LLMConnectionError,
    LLMResponseError,
)
from pybuild.llm import LLMProvider, LLMResponse, Message, create_llm_provider


class FakeCodeProvider(LLMProvider):
    """Fake ``LLMProvider`` returning controlled code strings for offline tests."""

    def __init__(
        self,
        response_content: str = "",
        *,
        error: Exception | None = None,
        raw_return: object | None = None,
    ) -> None:
        self.response_content = response_content
        self.error = error
        self.raw_return = raw_return
        self.recorded_messages: list[Sequence[Message]] = []

    def generate(self, messages: Sequence[Message]) -> LLMResponse:
        validated = self.validate_messages(messages)
        self.recorded_messages.append(validated)
        if self.error is not None:
            raise self.error
        if self.raw_return is not None:
            return self.raw_return  # type: ignore[return-value]
        return LLMResponse(
            content=self.response_content,
            provider="fake",
            model="fake-coder-v1",
            metadata={"fake": True},
        )


def _sample_analysis(*, clarification_questions: list[str] | None = None) -> RequirementAnalysis:
    """Build a realistic RequirementAnalysis fixture for CodeGenerator tests."""
    return RequirementAnalysis(
        problem_summary="Implement a function that computes the arithmetic mean of numbers.",
        functional_requirements=[
            "Accept a sequence of numbers and return the mean as a float.",
            "Raise ValueError if the input sequence is empty.",
        ],
        inputs=["numbers: list[float]"],
        outputs=["float representing arithmetic mean"],
        constraints=["Use Python standard library only."],
        edge_cases=["Empty list raises ValueError.", "Negative floats supported."],
        acceptance_criteria=["mean([1, 2, 3]) == 2.0", "mean([]) raises ValueError"],
        assumptions=["Input values are finite real numbers."],
        clarification_questions=clarification_questions or [],
    )


_VALID_CODE = (
    "def compute_mean(numbers: list[float]) -> float:\n"
    '    """Return the arithmetic mean of a non-empty list of numbers."""\n'
    "    if not numbers:\n"
    '        raise ValueError("numbers must not be empty")\n'
    "    return sum(numbers) / len(numbers)\n"
)


def test_code_generation_result_defaults_and_serialization() -> None:
    """CodeGenerationResult should keep independent defaults and serialize cleanly."""
    first = CodeGenerationResult(source_code=_VALID_CODE)
    second = CodeGenerationResult(source_code="def f() -> int:\n    return 1\n")

    assert first.language == "python"
    first.generation_notes.append("Note A")
    first.assumptions.append("Assumption A")

    assert second.generation_notes == []
    assert second.assumptions == []

    serialized = first.to_dict()
    assert serialized == {
        "source_code": _VALID_CODE,
        "language": "python",
        "generation_notes": ["Note A"],
        "assumptions": ["Assumption A"],
    }
    serialized["generation_notes"].append("Extra")
    assert "Extra" not in first.generation_notes


@pytest.mark.parametrize(
    ("kwargs", "bad_field"),
    [
        ({"source_code": ""}, "source_code"),
        ({"source_code": "   \n"}, "source_code"),
        ({"source_code": 123}, "source_code"),
        ({"source_code": _VALID_CODE, "language": "  "}, "language"),
        ({"source_code": _VALID_CODE, "generation_notes": "not-a-list"}, "generation_notes"),
        ({"source_code": _VALID_CODE, "assumptions": [123]}, "assumptions"),
    ],
)
def test_code_generation_result_validation(kwargs: dict[str, Any], bad_field: str) -> None:
    """Invalid CodeGenerationResult fields should raise CodeGenerationError."""
    with pytest.raises(CodeGenerationError, match=bad_field):
        CodeGenerationResult(**kwargs)


def test_prompt_construction_includes_all_analysis_fields() -> None:
    """Prompt builders should pass every RequirementAnalysis field into messages."""
    analysis = _sample_analysis(clarification_questions=["Should complex numbers be rejected?"])
    user_prompt = build_code_user_prompt(analysis)
    messages = build_code_generation_messages(analysis)

    assert len(messages) == 2
    assert messages[0].role == "system"
    assert messages[0].content == CODE_GENERATOR_SYSTEM_PROMPT
    assert "ONLY valid Python source code" in messages[0].content
    assert messages[1].role == "user"
    assert messages[1].content == user_prompt

    for expected in (
        analysis.problem_summary,
        analysis.functional_requirements[0],
        analysis.inputs[0],
        analysis.outputs[0],
        analysis.constraints[0],
        analysis.edge_cases[0],
        analysis.acceptance_criteria[0],
        analysis.assumptions[0],
        analysis.clarification_questions[0],
    ):
        assert expected in user_prompt


def test_code_generator_success_with_plain_python_source() -> None:
    """CodeGenerator should generate CodeGenerationResult from plain Python output."""
    analysis = _sample_analysis()
    provider = FakeCodeProvider(_VALID_CODE)
    generator = CodeGenerator(provider=provider)

    result = generator.generate(analysis)

    assert isinstance(result, CodeGenerationResult)
    assert result.source_code == _VALID_CODE
    assert result.language == "python"
    assert result.assumptions == analysis.assumptions
    assert any("ast.parse()" in note for note in result.generation_notes)
    assert any("not verified" in note for note in result.generation_notes)

    assert len(provider.recorded_messages) == 1
    sent = provider.recorded_messages[0]
    assert sent[0].role == "system"
    assert sent[1].role == "user"
    assert analysis.problem_summary in sent[1].content


@pytest.mark.parametrize("fence_lang", ["python", "py", ""])
def test_parser_accepts_single_outer_markdown_fence_and_preserves_formatting(
    fence_lang: str,
) -> None:
    """Parser should strip only the outer code fence and preserve indentation/newlines."""
    indented_code = (
        "class Calculator:\n"
        "    def add(self, a: int, b: int) -> int:\n"
        "        return a + b\n"
    )
    fenced = f"```{fence_lang}\n{indented_code}```\n"

    parsed = parse_generated_code(fenced)
    assert parsed == indented_code


@pytest.mark.parametrize(
    "empty_response",
    [
        "",
        "   \n\t ",
        "```python\n```",
        "```python\n   \n```",
    ],
)
def test_parser_and_generator_reject_empty_responses(empty_response: str) -> None:
    """Empty responses or empty code fences should raise CodeGenerationError."""
    provider = FakeCodeProvider(empty_response)
    generator = CodeGenerator(provider=provider)

    with pytest.raises(CodeGenerationError):
        generator.generate(_sample_analysis())


@pytest.mark.parametrize(
    "mixed_response",
    [
        f"Here is the solution:\n```python\n{_VALID_CODE}```",
        f"```python\n{_VALID_CODE}```\nHope this helps!",
        f"```python\n{_VALID_CODE}```\n\n```python\nprint(1)\n```",
        f"Sure, here is the Python code:\n{_VALID_CODE}",
        f"{_VALID_CODE}\nLet me know if you want tests too.",
    ],
)
def test_parser_rejects_prose_mixed_with_code(mixed_response: str) -> None:
    """Prose before/after code or multiple fenced blocks should be rejected."""
    with pytest.raises(CodeGenerationError):
        parse_generated_code(mixed_response)


def test_parser_rejects_invalid_python_syntax() -> None:
    """Invalid Python syntax should raise CodeGenerationError via ast.parse()."""
    broken_code = "def broken(a: int -> int:\n    return a\n"

    with pytest.raises(CodeGenerationError, match="AST syntax check"):
        parse_generated_code(broken_code)


def test_code_generator_can_skip_syntax_validation_when_configured() -> None:
    """Skipping AST check records that syntax checking was skipped."""
    provider = FakeCodeProvider("def broken(:\n    pass\n")
    generator = CodeGenerator(provider=provider)

    result = generator.generate(_sample_analysis(), validate_syntax=False)
    assert "skipped" in " ".join(result.generation_notes)


def test_code_generator_rejects_invalid_inputs_and_provider() -> None:
    """Invalid provider, RequirementAnalysis, or LLMResponse types raise CodeGenerationError."""
    with pytest.raises(CodeGenerationError, match="LLMProvider"):
        CodeGenerator(provider="not-a-provider")  # type: ignore[arg-type]

    generator = CodeGenerator(provider=FakeCodeProvider(_VALID_CODE))
    with pytest.raises(CodeGenerationError, match="RequirementAnalysis"):
        generator.generate({"problem_summary": "dict instead of model"})  # type: ignore[arg-type]

    bad_return_generator = CodeGenerator(
        provider=FakeCodeProvider(raw_return="not-an-llm-response")
    )
    with pytest.raises(CodeGenerationError, match="expected LLMResponse"):
        bad_return_generator.generate(_sample_analysis())


def test_code_generator_rejects_unresolved_clarification_questions_by_default() -> None:
    """Non-empty clarification_questions should block generation by default."""
    analysis = _sample_analysis(
        clarification_questions=["Should NaN values raise ValueError or be ignored?"]
    )
    provider = FakeCodeProvider(_VALID_CODE)
    generator = CodeGenerator(provider=provider)

    with pytest.raises(CodeGenerationError, match="clarification questions") as exc_info:
        generator.generate(analysis)

    assert isinstance(exc_info.value, AgentError)
    assert "Should NaN values raise ValueError or be ignored?" in str(exc_info.value)
    assert provider.recorded_messages == []


def test_code_generator_allows_unresolved_questions_when_explicitly_enabled() -> None:
    """Explicit opt-in generates code and records unresolved questions in notes."""
    analysis = _sample_analysis(
        clarification_questions=["Should NaN values raise ValueError?"]
    )
    provider = FakeCodeProvider(_VALID_CODE)
    generator = CodeGenerator(provider=provider)

    result = generator.generate(analysis, allow_unresolved_questions=True)

    assert result.source_code == _VALID_CODE
    assert any(
        "Should NaN values raise ValueError?" in note
        for note in result.generation_notes
    )


@pytest.mark.parametrize(
    "provider_exc",
    [
        LLMConnectionError("Connection refused"),
        LLMResponseError("HTTP error 500"),
        RuntimeError("Unexpected failure"),
    ],
)
def test_code_generator_propagates_provider_exceptions(provider_exc: Exception) -> None:
    """Provider exceptions must propagate without being swallowed."""
    provider = FakeCodeProvider(error=provider_exc)
    generator = CodeGenerator(provider=provider)

    with pytest.raises(type(provider_exc), match=str(provider_exc)):
        generator.generate(_sample_analysis())


def test_end_to_end_analysis_to_code_generation_with_factory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Settings + factory -> RequirementAnalyzer -> CodeGenerator flow works offline."""

    class _FakeHTTPResponse:
        status = 200

        def __init__(self, body: bytes) -> None:
            self._body = body

        def read(self) -> bytes:
            return self._body

        def __enter__(self) -> _FakeHTTPResponse:
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
            return False

    analysis_json = json.dumps(
        {
            "problem_summary": "Implement compute_mean(numbers) returning the arithmetic mean.",
            "functional_requirements": ["Compute arithmetic mean", "Raise ValueError on empty input"],
            "inputs": ["numbers: list[float]"],
            "outputs": ["float"],
            "constraints": ["Standard library only"],
            "edge_cases": ["Empty list"],
            "acceptance_criteria": ["compute_mean([2, 4]) == 3.0"],
            "assumptions": ["All inputs are valid numbers."],
            "clarification_questions": [],
        }
    )

    responses = iter(
        [
            json.dumps(
                {
                    "model": "qwen2.5-coder:7b",
                    "message": {"role": "assistant", "content": analysis_json},
                    "done": True,
                }
            ).encode("utf-8"),
            json.dumps(
                {
                    "model": "qwen2.5-coder:7b",
                    "message": {
                        "role": "assistant",
                        "content": f"```python\n{_VALID_CODE}```",
                    },
                    "done": True,
                }
            ).encode("utf-8"),
        ]
    )

    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda request, timeout: _FakeHTTPResponse(next(responses)),
    )

    settings = load_settings(
        environ={"PYBUILD_LLM_PROVIDER": "ollama"},
        project_root=tmp_path,
    )
    provider = create_llm_provider(settings)
    analyzer = RequirementAnalyzer(provider=provider)
    generator = CodeGenerator(provider=provider)

    analysis = analyzer.analyze("Write a function to compute the arithmetic mean of numbers.")
    result = generator.generate(analysis)

    assert isinstance(result, CodeGenerationResult)
    assert result.source_code == _VALID_CODE
    assert result.language == "python"
    assert result.assumptions == ["All inputs are valid numbers."]
