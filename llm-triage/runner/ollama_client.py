"""HTTP client for local Ollama (127.0.0.1:11434) with strict system-message guard."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Literal

import requests

DEFAULT_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "devsecops-base"
DEFAULT_CONNECT_TIMEOUT = 3.0
DEFAULT_READ_TIMEOUT = 90.0

EndpointMode = Literal["openai_compat", "ollama_chat"]


class BackendUnavailableError(Exception):
    """Raised when Ollama is unreachable, times out, or is overloaded (DEFERRED)."""


class BackendProtocolError(Exception):
    """Raised on unexpected HTTP status or malformed transport response (ERROR)."""


@dataclass(frozen=True)
class LlmCallResult:
    raw_content: str
    latency_ms: int
    prompt_eval_count: int | None
    eval_count: int | None
    endpoint: str


class OllamaClient:
    """Thin client calling local Ollama via /v1/chat/completions or /api/chat."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        endpoint_mode: EndpointMode = "openai_compat",
        connect_timeout: float = DEFAULT_CONNECT_TIMEOUT,
        read_timeout: float = DEFAULT_READ_TIMEOUT,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.endpoint_mode: EndpointMode = endpoint_mode
        self.connect_timeout = connect_timeout
        self.read_timeout = read_timeout
        self._session = session or requests.Session()

    def chat_json(
        self,
        *,
        task: str,
        system_prompt: str,
        user_prompt: str,
        output_schema: dict[str, Any],
        temperature: float,
        num_predict: int,
        seed: int | None = None,
    ) -> LlmCallResult:
        """Send a structured-output chat request; always requires a system message."""
        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise ValueError("System message is required for every LLM request.")
        if not isinstance(user_prompt, str) or not user_prompt.strip():
            raise ValueError("User message is required for every LLM request.")

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        if self.endpoint_mode == "openai_compat":
            endpoint = "/v1/chat/completions"
            payload: dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "temperature": temperature,
                "max_tokens": num_predict,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": f"{task}_output",
                        "strict": True,
                        "schema": output_schema,
                    },
                },
            }
            if seed is not None:
                payload["seed"] = seed
        elif self.endpoint_mode == "ollama_chat":
            endpoint = "/api/chat"
            options: dict[str, Any] = {
                "temperature": temperature,
                "num_predict": num_predict,
            }
            if seed is not None:
                options["seed"] = seed
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "format": output_schema,
                "options": options,
            }
        else:
            raise ValueError(f"Unsupported endpoint_mode: {self.endpoint_mode}")

        # Defensive invariant check right before transmission (AGENTS.md rule 5).
        if (
            not payload.get("messages")
            or payload["messages"][0].get("role") != "system"
            or not str(payload["messages"][0].get("content", "")).strip()
        ):
            raise RuntimeError("Invariant violated: request missing system message.")

        url = f"{self.base_url}{endpoint}"
        started = time.monotonic()
        try:
            response = self._session.post(
                url,
                json=payload,
                timeout=(self.connect_timeout, self.read_timeout),
            )
        except (requests.ConnectionError, requests.Timeout) as exc:
            raise BackendUnavailableError(
                f"LLM backend unreachable or timed out: {type(exc).__name__}"
            ) from exc
        except requests.RequestException as exc:
            raise BackendProtocolError(
                f"HTTP client error: {type(exc).__name__}"
            ) from exc

        latency_ms = max(0, int((time.monotonic() - started) * 1000))

        if response.status_code in (429, 503):
            raise BackendUnavailableError(
                f"LLM backend overloaded (HTTP {response.status_code})"
            )
        if response.status_code >= 400:
            raise BackendProtocolError(f"LLM backend HTTP {response.status_code}")

        try:
            data = response.json()
        except ValueError as exc:
            raise BackendProtocolError("LLM backend returned non-JSON HTTP body") from exc

        if self.endpoint_mode == "openai_compat":
            raw_content, prompt_tokens, completion_tokens = _parse_openai_response(data)
        else:
            raw_content, prompt_tokens, completion_tokens = _parse_ollama_chat_response(
                data
            )

        return LlmCallResult(
            raw_content=raw_content,
            latency_ms=latency_ms,
            prompt_eval_count=prompt_tokens,
            eval_count=completion_tokens,
            endpoint=endpoint,
        )


def _as_non_neg_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _parse_openai_response(data: dict[str, Any]) -> tuple[str, int | None, int | None]:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise BackendProtocolError("OpenAI-compatible response missing choices")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise BackendProtocolError("OpenAI-compatible response missing message.content")
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    return (
        content,
        _as_non_neg_int(usage.get("prompt_tokens")),
        _as_non_neg_int(usage.get("completion_tokens")),
    )


def _parse_ollama_chat_response(
    data: dict[str, Any],
) -> tuple[str, int | None, int | None]:
    message = data.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise BackendProtocolError("Ollama /api/chat response missing message.content")
    return (
        content,
        _as_non_neg_int(data.get("prompt_eval_count")),
        _as_non_neg_int(data.get("eval_count")),
    )
