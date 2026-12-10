"""Mocked unit tests for OllamaProvider and factory integration (Milestone 2B)."""

from __future__ import annotations

import io
import json
from pathlib import Path
import socket
from typing import Any
import urllib.error
import urllib.request

import pytest

from pybuild.core.config import load_settings
from pybuild.core.exceptions import (
    LLMConnectionError,
    LLMResponseError,
    LLMValidationError,
    UnsupportedProviderError,
)
from pybuild.llm import (
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    LLMResponse,
    Message,
    MockLLMProvider,
    OllamaProvider,
    SUPPORTED_PROVIDERS,
    create_llm_provider,
)


class _FakeHTTPResponse:
    """Minimal context-manager HTTP response stub for mocking ``urlopen``."""

    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        return False


def _ollama_payload(
    *,
    content: str = "def add(a: int, b: int) -> int:\n    return a + b",
    model: str = DEFAULT_OLLAMA_MODEL,
    **extra: Any,
) -> bytes:
    """Build a serialized Ollama ``/api/chat`` JSON response payload."""
    data: dict[str, Any] = {
        "model": model,
        "created_at": "2026-12-10T12:00:00Z",
        "message": {"role": "assistant", "content": content},
        "done": True,
        "done_reason": "stop",
        "total_duration": 125000000,
        "load_duration": 15000000,
        "prompt_eval_count": 24,
        "prompt_eval_duration": 40000000,
        "eval_count": 18,
        "eval_duration": 70000000,
    }
    data.update(extra)
    return json.dumps(data).encode("utf-8")


def test_ollama_provider_successful_response_and_message_mapping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OllamaProvider should POST formatted messages and return LLMResponse."""
    captured: dict[str, Any] = {}

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> _FakeHTTPResponse:
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["timeout"] = timeout
        captured["headers"] = dict(request.header_items())
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return _FakeHTTPResponse(_ollama_payload())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    provider = OllamaProvider()
    messages = [
        Message(role="system", content="You write concise Python."),
        Message(role="user", content="Write an add function."),
        Message(role="assistant", content="Sure, let me confirm types."),
        Message(role="user", content="Use int annotations."),
    ]

    response = provider.generate(messages)

    assert isinstance(response, LLMResponse)
    assert response.provider == "ollama"
    assert response.model == DEFAULT_OLLAMA_MODEL
    assert "def add(a: int, b: int) -> int:" in response.content

    assert captured["url"] == f"{DEFAULT_OLLAMA_BASE_URL}/api/chat"
    assert captured["method"] == "POST"
    assert captured["timeout"] == 30.0
    assert captured["body"]["model"] == DEFAULT_OLLAMA_MODEL
    assert captured["body"]["stream"] is False
    assert captured["body"]["messages"] == [
        {"role": "system", "content": "You write concise Python."},
        {"role": "user", "content": "Write an add function."},
        {"role": "assistant", "content": "Sure, let me confirm types."},
        {"role": "user", "content": "Use int annotations."},
    ]


def test_ollama_provider_model_and_metadata_extraction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OllamaProvider should use configured model and extract duration/token metadata."""
    raw = _ollama_payload(
        content="print('hello')",
        model="qwen2.5-coder:7b",
        total_duration=987654,
        prompt_eval_count=12,
        eval_count=6,
    )
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda request, timeout: _FakeHTTPResponse(raw),
    )

    provider = OllamaProvider(
        model="qwen2.5-coder:7b",
        base_url="http://localhost:11434/",
        timeout_seconds=45,
    )
    response = provider.generate([Message(role="user", content="Say hello")])

    assert response.model == "qwen2.5-coder:7b"
    assert response.metadata["mock"] is False
    assert response.metadata["base_url"] == "http://localhost:11434"
    assert response.metadata["done"] is True
    assert response.metadata["done_reason"] == "stop"
    assert response.metadata["total_duration"] == 987654
    assert response.metadata["prompt_eval_count"] == 12
    assert response.metadata["eval_count"] == 6
    assert response.metadata["token_usage"] == {
        "prompt_tokens": 12,
        "completion_tokens": 6,
        "total_tokens": 18,
    }


@pytest.mark.parametrize(
    "invalid_messages",
    [
        [],
        (),
        None,
        "not a message list",
        ["plain string"],
        [Message(role="user", content="ok"), 123],
    ],
)
def test_ollama_provider_rejects_empty_or_invalid_messages(
    invalid_messages: object,
) -> None:
    """Empty or non-Message collections should fail validation before HTTP calls."""
    provider = OllamaProvider()
    with pytest.raises(LLMValidationError):
        provider.generate(invalid_messages)  # type: ignore[arg-type]


def test_ollama_provider_handles_connection_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Connection errors should raise LLMConnectionError with a clear message."""

    def raise_refused(request: urllib.request.Request, timeout: float) -> None:
        raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))

    monkeypatch.setattr(urllib.request, "urlopen", raise_refused)

    provider = OllamaProvider()
    with pytest.raises(LLMConnectionError, match="Failed to connect to Ollama"):
        provider.generate([Message(role="user", content="Hi")])


@pytest.mark.parametrize(
    "timeout_exc",
    [
        TimeoutError("timed out"),
        socket.timeout("timed out"),
        urllib.error.URLError(TimeoutError("timed out")),
    ],
)
def test_ollama_provider_handles_timeout(
    monkeypatch: pytest.MonkeyPatch,
    timeout_exc: Exception,
) -> None:
    """Timeouts should raise LLMConnectionError."""

    def raise_timeout(request: urllib.request.Request, timeout: float) -> None:
        raise timeout_exc

    monkeypatch.setattr(urllib.request, "urlopen", raise_timeout)

    provider = OllamaProvider(timeout_seconds=12)
    with pytest.raises(LLMConnectionError, match="timed out after 12s"):
        provider.generate([Message(role="user", content="Hi")])


def test_ollama_provider_handles_http_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unsuccessful HTTP responses should raise LLMResponseError."""

    def raise_http_error(request: urllib.request.Request, timeout: float) -> None:
        raise urllib.error.HTTPError(
            url=request.full_url,
            code=404,
            msg="Not Found",
            hdrs=None,  # type: ignore[arg-type]
            fp=io.BytesIO(b'{"error": "model not found"}'),
        )

    monkeypatch.setattr(urllib.request, "urlopen", raise_http_error)

    provider = OllamaProvider()
    with pytest.raises(LLMResponseError, match="HTTP error 404"):
        provider.generate([Message(role="user", content="Hi")])


def test_ollama_provider_handles_invalid_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed JSON payloads should raise LLMResponseError."""
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda request, timeout: _FakeHTTPResponse(b"{not-valid-json"),
    )

    provider = OllamaProvider()
    with pytest.raises(LLMResponseError, match="invalid JSON"):
        provider.generate([Message(role="user", content="Hi")])


@pytest.mark.parametrize(
    "payload_obj",
    [
        ["unexpected", "list"],
        {"model": "qwen2.5-coder:7b"},
        {"model": "qwen2.5-coder:7b", "message": "not a dict"},
        {"model": "qwen2.5-coder:7b", "message": {"role": "assistant"}},
        {"model": "qwen2.5-coder:7b", "message": {"role": "assistant", "content": "   "}},
        {"model": "qwen2.5-coder:7b", "message": {"role": "assistant", "content": None}},
    ],
)
def test_ollama_provider_handles_missing_or_unexpected_content(
    monkeypatch: pytest.MonkeyPatch,
    payload_obj: object,
) -> None:
    """Unexpected payload structures or missing message content raise LLMResponseError."""
    raw = json.dumps(payload_obj).encode("utf-8")
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda request, timeout: _FakeHTTPResponse(raw),
    )

    provider = OllamaProvider()
    with pytest.raises(LLMResponseError):
        provider.generate([Message(role="user", content="Hi")])


def test_factory_selects_ollama_with_configured_settings(tmp_path: Path) -> None:
    """Factory should construct OllamaProvider from Settings when configured."""
    settings = load_settings(
        environ={
            "PYBUILD_LLM_PROVIDER": "ollama",
            "PYBUILD_LLM_MODEL": "qwen2.5-coder:7b",
            "PYBUILD_OLLAMA_BASE_URL": "http://localhost:11434/",
            "PYBUILD_LLM_TIMEOUT_SECONDS": "60",
        },
        project_root=tmp_path,
    )

    provider = create_llm_provider(settings)

    assert "ollama" in SUPPORTED_PROVIDERS
    assert "mock" in SUPPORTED_PROVIDERS
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "qwen2.5-coder:7b"
    assert provider.base_url == "http://localhost:11434"
    assert provider.timeout_seconds == 60.0


def test_factory_keeps_mock_as_default_and_rejects_unknown(tmp_path: Path) -> None:
    """Mock remains the default provider and unsupported names still raise."""
    default_settings = load_settings(environ={}, project_root=tmp_path)
    default_provider = create_llm_provider(default_settings)
    assert isinstance(default_provider, MockLLMProvider)

    response = default_provider.generate([Message(role="user", content="Hello")])
    assert response.provider == "mock"
    assert response.metadata["mock"] is True

    bad_settings = load_settings(
        environ={"PYBUILD_LLM_PROVIDER": "unsupported_vendor"},
        project_root=tmp_path,
    )
    with pytest.raises(UnsupportedProviderError, match="unsupported_vendor"):
        create_llm_provider(bad_settings)
