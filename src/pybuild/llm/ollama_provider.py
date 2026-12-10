"""Local Ollama LLM provider integration using the Ollama HTTP chat API."""

from __future__ import annotations

from collections.abc import Sequence
import json
import socket
from typing import Any
import urllib.error
from urllib.parse import urlparse
import urllib.request

from pybuild.core.exceptions import (
    LLMConnectionError,
    LLMResponseError,
    LLMValidationError,
)
from pybuild.llm.base import LLMProvider
from pybuild.llm.models import LLMResponse, Message

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "qwen2.5-coder:7b"
DEFAULT_OLLAMA_TIMEOUT_SECONDS = 30

_METADATA_FIELDS: tuple[str, ...] = (
    "done",
    "done_reason",
    "created_at",
    "total_duration",
    "load_duration",
    "prompt_eval_count",
    "prompt_eval_duration",
    "eval_count",
    "eval_duration",
)


def _normalize_base_url(base_url: str) -> str:
    """Validate and normalize the Ollama base URL."""
    if not isinstance(base_url, str) or not base_url.strip():
        raise LLMValidationError("Ollama base_url must be a non-empty string.")
    normalized = base_url.strip().rstrip("/")
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise LLMValidationError(
            f"Invalid Ollama base_url: {base_url!r}. "
            "Expected an http:// or https:// URL."
        )
    return normalized


def _validate_timeout(timeout_seconds: int | float) -> float:
    """Validate request timeout is a positive number."""
    if isinstance(timeout_seconds, bool) or not isinstance(
        timeout_seconds, (int, float)
    ):
        raise LLMValidationError(
            f"Ollama timeout_seconds must be a number, got {type(timeout_seconds).__name__}."
        )
    if timeout_seconds <= 0:
        raise LLMValidationError(
            f"Ollama timeout_seconds must be greater than 0, got {timeout_seconds}."
        )
    return float(timeout_seconds)


def _extract_metadata(
    data: dict[str, Any],
    provider_name: str,
    base_url: str,
) -> dict[str, Any]:
    """Extract duration, completion, and token-usage metadata from Ollama response."""
    metadata: dict[str, Any] = {
        "provider": provider_name,
        "base_url": base_url,
        "mock": False,
    }
    for key in _METADATA_FIELDS:
        value = data.get(key)
        if value is not None:
            metadata[key] = value

    prompt_tokens = data.get("prompt_eval_count")
    completion_tokens = data.get("eval_count")
    has_prompt = isinstance(prompt_tokens, int) and not isinstance(prompt_tokens, bool)
    has_completion = isinstance(completion_tokens, int) and not isinstance(
        completion_tokens, bool
    )
    if has_prompt or has_completion:
        token_usage: dict[str, int] = {}
        if has_prompt:
            token_usage["prompt_tokens"] = prompt_tokens
        if has_completion:
            token_usage["completion_tokens"] = completion_tokens
        if has_prompt and has_completion:
            token_usage["total_tokens"] = prompt_tokens + completion_tokens
        metadata["token_usage"] = token_usage

    return metadata


class OllamaProvider(LLMProvider):
    """Concrete ``LLMProvider`` communicating with a local Ollama server.

    Sends chat completion requests to ``<base_url>/api/chat`` with
    ``stream=False`` using Python's standard-library HTTP client.
    """

    provider_name: str = "ollama"

    def __init__(
        self,
        model: str = DEFAULT_OLLAMA_MODEL,
        base_url: str = DEFAULT_OLLAMA_BASE_URL,
        timeout_seconds: int | float = DEFAULT_OLLAMA_TIMEOUT_SECONDS,
    ) -> None:
        if not isinstance(model, str) or not model.strip():
            raise LLMValidationError("Ollama model identifier must be a non-empty string.")
        self.model: str = model.strip()
        self.base_url: str = _normalize_base_url(base_url)
        self.timeout_seconds: float = _validate_timeout(timeout_seconds)
        self.chat_url: str = f"{self.base_url}/api/chat"

    def _post_chat(self, payload: dict[str, Any]) -> bytes:
        """Send a POST request to the Ollama chat endpoint and return raw bytes."""
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url=self.chat_url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                status = getattr(response, "status", 200)
                if status is not None and not (200 <= int(status) < 300):
                    raise LLMResponseError(
                        f"Ollama returned unsuccessful HTTP status {status} "
                        f"from {self.chat_url}."
                    )
                return response.read()
        except urllib.error.HTTPError as exc:
            error_detail = ""
            try:
                raw_err = exc.read()
                if raw_err:
                    error_detail = f" - {raw_err.decode('utf-8', errors='replace').strip()}"
            except OSError:
                pass
            raise LLMResponseError(
                f"Ollama HTTP error {exc.code} from {self.chat_url}{error_detail}"
            ) from exc
        except (TimeoutError, socket.timeout) as exc:
            raise LLMConnectionError(
                f"Ollama request timed out after {self.timeout_seconds:g}s "
                f"at {self.chat_url}."
            ) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise LLMConnectionError(
                    f"Ollama request timed out after {self.timeout_seconds:g}s "
                    f"at {self.chat_url}."
                ) from exc
            raise LLMConnectionError(
                f"Failed to connect to Ollama at {self.chat_url}: {exc.reason}. "
                "Ensure Ollama is running locally."
            ) from exc
        except OSError as exc:
            raise LLMConnectionError(
                f"Network error communicating with Ollama at {self.chat_url}: {exc}."
            ) from exc

    def _parse_response(self, raw_bytes: bytes) -> LLMResponse:
        """Parse and validate JSON returned by Ollama's ``/api/chat`` endpoint."""
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise LLMResponseError(
                f"Ollama returned non-UTF-8 response bytes: {exc}."
            ) from exc

        try:
            data = json.loads(decoded)
        except json.JSONDecodeError as exc:
            raise LLMResponseError(
                f"Ollama returned invalid JSON: {exc.msg}."
            ) from exc

        if not isinstance(data, dict):
            raise LLMResponseError(
                f"Unexpected Ollama response type: expected JSON object, got {type(data).__name__}."
            )

        message_obj = data.get("message")
        if not isinstance(message_obj, dict):
            raise LLMResponseError(
                "Unexpected Ollama response structure: missing 'message' object."
            )

        content = message_obj.get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError(
                "Ollama response is missing generated 'message.content'."
            )

        raw_model = data.get("model")
        response_model = (
            raw_model.strip()
            if isinstance(raw_model, str) and raw_model.strip()
            else self.model
        )

        metadata = _extract_metadata(data, self.provider_name, self.base_url)

        return LLMResponse(
            content=content,
            provider=self.provider_name,
            model=response_model,
            metadata=metadata,
        )

    def generate(self, messages: Sequence[Message]) -> LLMResponse:
        """Generate a completion using Ollama's ``/api/chat`` endpoint.

        Args:
            messages: Non-empty sequence of ``Message`` objects.

        Returns:
            Normalized ``LLMResponse`` with generated text and Ollama metadata.

        Raises:
            LLMValidationError: If ``messages`` is empty or invalid.
            LLMConnectionError: If connecting to Ollama fails or times out.
            LLMResponseError: If Ollama returns an HTTP error, invalid JSON,
                or an unexpected response payload.
        """
        validated = self.validate_messages(messages)
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in validated
            ],
            "stream": False,
        }
        raw_bytes = self._post_chat(payload)
        return self._parse_response(raw_bytes)
