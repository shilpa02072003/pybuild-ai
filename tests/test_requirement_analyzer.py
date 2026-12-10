"""Tests for Milestone 3 Requirement Analyzer, models, prompts, and parser."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
import json
from typing import Any
import urllib.request

import pytest

from pybuild.agents import (
    REQUIREMENT_ANALYZER_SYSTEM_PROMPT,
    REQUIREMENT_SCHEMA_FIELDS,
    RequirementAnalysis,
    RequirementAnalyzer,
    build_requirement_analysis_messages,
    parse_requirement_analysis,
)
from pybuild.core.config import load_settings
from pybuild.core.exceptions import (
    AgentError,
    LLMConnectionError,
    LLMResponseError,
    RequirementAnalysisError,
)
from pybuild.llm import (
    LLMProvider,
    LLMResponse,
    Message,
    MockLLMProvider,
    create_llm_provider,
)


class FakeJSONProvider(LLMProvider):
    """Fake ``LLMProvider`` returning controlled responses for offline tests."""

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
            model="fake-json-v1",
            metadata={"fake": True},
        )


def _valid_analysis_dict() -> dict[str, Any]:
    """Return a valid dictionary matching the RequirementAnalysis JSON schema."""
    return {
        "problem_summary": "Build a function that checks whether a word is a palindrome.",
        "functional_requirements": [
            "Normalize casing and ignore surrounding whitespace.",
            "Return True if the text reads the same forwards and backwards.",
        ],
        "inputs": ["text: str"],
        "outputs": ["bool indicating palindrome status"],
        "constraints": ["Use Python standard library only."],
        "edge_cases": ["Empty string", "Mixed-case characters", "Single character"],
        "acceptance_criteria": [
            "Returns True for 'Racecar'.",
            "Returns False for 'python'.",
        ],
        "assumptions": ["Whitespace inside phrases is preserved unless specified."],
        "clarification_questions": [],
    }


def test_requirement_analysis_mutable_list_defaults_are_independent() -> None:
    """Separate RequirementAnalysis instances must not share list references."""
    first = RequirementAnalysis(problem_summary="First task")
    second = RequirementAnalysis(problem_summary="Second task")

    first.functional_requirements.append("Must compute sum")
    first.inputs.append("numbers: list[int]")
    first.edge_cases.append("Empty list")

    assert second.functional_requirements == []
    assert second.inputs == []
    assert second.outputs == []
    assert second.constraints == []
    assert second.edge_cases == []
    assert second.acceptance_criteria == []
    assert second.assumptions == []
    assert second.clarification_questions == []


def test_requirement_analysis_to_dict_returns_independent_lists() -> None:
    """``to_dict()`` should return a plain dictionary with copied lists."""
    analysis = RequirementAnalysis(**_valid_analysis_dict())
    serialized = analysis.to_dict()

    assert serialized["problem_summary"] == analysis.problem_summary
    serialized["inputs"].append("extra")
    assert "extra" not in analysis.inputs


def test_system_prompt_contains_required_instructions_and_schema() -> None:
    """System prompt should specify analyst role, JSON-only rule, and schema fields."""
    prompt = REQUIREMENT_ANALYZER_SYSTEM_PROMPT
    assert "senior Python requirements analyst" in prompt
    assert "ONLY valid JSON" in prompt
    assert "NEVER generate Python implementation code" in prompt
    for field_name in REQUIREMENT_SCHEMA_FIELDS:
        assert f'"{field_name}"' in prompt


def test_build_requirement_analysis_messages_structure() -> None:
    """Message builder should construct system and user Message objects cleanly."""
    messages = build_requirement_analysis_messages("  Sort a list of integers.  ")

    assert len(messages) == 2
    assert messages[0].role == "system"
    assert messages[0].content == REQUIREMENT_ANALYZER_SYSTEM_PROMPT
    assert messages[1].role == "user"
    assert "Sort a list of integers." in messages[1].content


def test_analyzer_valid_requirement_analysis() -> None:
    """RequirementAnalyzer should return a populated RequirementAnalysis from valid JSON."""
    payload = _valid_analysis_dict()
    provider = FakeJSONProvider(json.dumps(payload))
    analyzer = RequirementAnalyzer(provider=provider)

    result = analyzer.analyze("Write a function to check if a word is a palindrome.")

    assert isinstance(result, RequirementAnalysis)
    assert result.problem_summary == payload["problem_summary"]
    assert result.functional_requirements == payload["functional_requirements"]
    assert result.inputs == payload["inputs"]
    assert result.outputs == payload["outputs"]
    assert result.constraints == payload["constraints"]
    assert result.edge_cases == payload["edge_cases"]
    assert result.acceptance_criteria == payload["acceptance_criteria"]
    assert result.assumptions == payload["assumptions"]
    assert result.clarification_questions == []

    assert len(provider.recorded_messages) == 1
    sent = provider.recorded_messages[0]
    assert sent[0].role == "system"
    assert sent[1].role == "user"
    assert "palindrome" in sent[1].content


def test_parser_accepts_clean_fenced_json() -> None:
    """Parser should unwrap a single outer ```json fence containing valid schema JSON."""
    raw = f"```json\n{json.dumps(_valid_analysis_dict())}\n```"
    result = parse_requirement_analysis(raw)
    assert result.problem_summary.startswith("Build a function")


@pytest.mark.parametrize("bad_input", ["", "   \n\t ", None, 123])
def test_analyzer_rejects_empty_or_non_string_user_input(bad_input: object) -> None:
    """Empty, whitespace-only, or non-string requests should raise RequirementAnalysisError."""
    provider = FakeJSONProvider(json.dumps(_valid_analysis_dict()))
    analyzer = RequirementAnalyzer(provider=provider)

    with pytest.raises(RequirementAnalysisError) as exc_info:
        analyzer.analyze(bad_input)  # type: ignore[arg-type]

    assert isinstance(exc_info.value, AgentError)
    assert provider.recorded_messages == []


@pytest.mark.parametrize(
    "invalid_json",
    [
        "not json at all",
        "{unclosed json",
        '["a", "json", "array"]',
        "Here is my analysis: {}",
    ],
)
def test_parser_rejects_malformed_or_non_object_json(invalid_json: str) -> None:
    """Malformed JSON or non-object JSON should raise RequirementAnalysisError."""
    with pytest.raises(RequirementAnalysisError):
        parse_requirement_analysis(invalid_json)


@pytest.mark.parametrize("empty_content", ["", "   \n  "])
def test_analyzer_rejects_empty_llm_response(empty_content: str) -> None:
    """Empty or whitespace-only provider content should raise RequirementAnalysisError."""
    provider = FakeJSONProvider(empty_content)
    analyzer = RequirementAnalyzer(provider=provider)

    with pytest.raises(RequirementAnalysisError, match="empty"):
        analyzer.analyze("Build a CLI timer.")


def test_analyzer_rejects_non_llm_response_return() -> None:
    """Provider returning a non-LLMResponse object should raise RequirementAnalysisError."""
    provider = FakeJSONProvider(raw_return={"content": "{}"})
    analyzer = RequirementAnalyzer(provider=provider)

    with pytest.raises(RequirementAnalysisError, match="expected LLMResponse"):
        analyzer.analyze("Build a CLI timer.")


@pytest.mark.parametrize("missing_field", REQUIREMENT_SCHEMA_FIELDS)
def test_parser_rejects_missing_required_fields(missing_field: str) -> None:
    """Every schema field is required; omitting any key raises RequirementAnalysisError."""
    payload = _valid_analysis_dict()
    del payload[missing_field]

    with pytest.raises(RequirementAnalysisError, match=missing_field):
        parse_requirement_analysis(json.dumps(payload))


@pytest.mark.parametrize(
    ("field_name", "bad_value"),
    [
        ("problem_summary", ""),
        ("problem_summary", "   "),
        ("problem_summary", 42),
        ("functional_requirements", "should be a list"),
        ("inputs", {"key": "value"}),
        ("outputs", 100),
        ("constraints", None),
        ("edge_cases", True),
        ("acceptance_criteria", "criterion"),
        ("assumptions", 3.14),
        ("clarification_questions", "none"),
    ],
)
def test_parser_rejects_invalid_field_types(field_name: str, bad_value: object) -> None:
    """Invalid field types or empty problem_summary should raise RequirementAnalysisError."""
    payload = _valid_analysis_dict()
    payload[field_name] = bad_value

    with pytest.raises(RequirementAnalysisError, match=field_name):
        parse_requirement_analysis(json.dumps(payload))


@pytest.mark.parametrize(
    ("field_name", "bad_list"),
    [
        ("functional_requirements", [123]),
        ("inputs", ["valid", None]),
        ("outputs", [True]),
        ("constraints", [{"nested": "dict"}]),
        ("edge_cases", [""]),
        ("acceptance_criteria", ["valid", "   "]),
        ("assumptions", [["nested"]]),
        ("clarification_questions", [4.5]),
    ],
)
def test_parser_rejects_lists_with_non_string_or_blank_items(
    field_name: str, bad_list: list[object]
) -> None:
    """List fields containing non-string or blank values should raise RequirementAnalysisError."""
    payload = _valid_analysis_dict()
    payload[field_name] = bad_list

    with pytest.raises(RequirementAnalysisError, match=field_name):
        parse_requirement_analysis(json.dumps(payload))


@pytest.mark.parametrize(
    "provider_exc",
    [
        LLMConnectionError("Failed to connect to Ollama"),
        LLMResponseError("HTTP error 500"),
        RuntimeError("Unexpected provider failure"),
    ],
)
def test_analyzer_propagates_provider_exceptions(provider_exc: Exception) -> None:
    """Provider errors should propagate cleanly without being swallowed."""
    provider = FakeJSONProvider(error=provider_exc)
    analyzer = RequirementAnalyzer(provider=provider)

    with pytest.raises(type(provider_exc), match=str(provider_exc)):
        analyzer.analyze("Build a calculator.")


def test_analyzer_requires_llm_provider_instance() -> None:
    """Constructing RequirementAnalyzer with a non-provider raises RequirementAnalysisError."""
    with pytest.raises(RequirementAnalysisError, match="LLMProvider"):
        RequirementAnalyzer(provider="not a provider")  # type: ignore[arg-type]


def test_analyzer_rejects_unstructured_mock_provider_output_cleanly() -> None:
    """Existing MockLLMProvider remains unchanged and non-JSON output is rejected cleanly."""
    mock_provider = MockLLMProvider()
    analyzer = RequirementAnalyzer(provider=mock_provider)

    with pytest.raises(RequirementAnalysisError, match="Failed to parse"):
        analyzer.analyze("Create a hello world function.")


def test_analyzer_integrates_with_factory_provider(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RequirementAnalyzer should work seamlessly with providers from create_llm_provider()."""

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

    ollama_payload = {
        "model": "qwen2.5-coder:7b",
        "message": {
            "role": "assistant",
            "content": json.dumps(_valid_analysis_dict()),
        },
        "done": True,
    }
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda request, timeout: _FakeHTTPResponse(json.dumps(ollama_payload).encode("utf-8")),
    )

    settings = load_settings(
        environ={"PYBUILD_LLM_PROVIDER": "ollama"},
        project_root=tmp_path,
    )
    provider = create_llm_provider(settings)
    analyzer = RequirementAnalyzer(provider=provider)

    result = analyzer.analyze("Check if a word is a palindrome.")
    assert isinstance(result, RequirementAnalysis)
    assert result.problem_summary.startswith("Build a function")
