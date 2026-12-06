"""Zero-cost / low-cost LLM client implementations for offline and cloud inference."""

from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Any, Literal, Protocol, cast, runtime_checkable

import httpx
from pydantic import BaseModel, Field
from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_exponential

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_OLLAMA_MODEL = "llama3.2"
DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "meta-llama/llama-3.3-70b-instruct:free"
DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


@runtime_checkable
class LLMClient(Protocol):
    """Protocol for structured JSON-output LLM clients."""

    def complete_json(self, *, system_prompt: str, user_prompt: str) -> str:
        """Return a JSON string completion for the given system and user prompts."""
        ...


class LLMConfig(BaseModel):
    """Configuration for an LLM provider endpoint."""

    provider: Literal["ollama", "openai_compat", "gemini"]
    model: str
    base_url: str
    api_key: str | None = None
    timeout_seconds: float = Field(default=60.0, gt=0.0)


def _is_retryable_http_error(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or 500 <= status < 600
    return isinstance(exc, httpx.TransportError)


def _default_retrying() -> Retrying:
    return Retrying(
        retry=retry_if_exception(_is_retryable_http_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.05, min=0.05, max=1.0),
        reraise=True,
    )


class OpenAICompatLLMClient:
    """Client for OpenAI-compatible endpoints (Ollama, Groq, OpenRouter `:free`)."""

    def __init__(self, config: LLMConfig, *, client: httpx.Client | None = None) -> None:
        self.config = config
        self._client = client or httpx.Client(timeout=config.timeout_seconds)

    def complete_json(self, *, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.config.base_url.rstrip('/')}/chat/completions"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.0,
        }

        def _post() -> dict[str, Any]:
            resp = self._client.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.config.timeout_seconds,
            )
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())

        data = _default_retrying()(_post)
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError("OpenAI-compatible response missing 'choices'")
        first = cast(dict[str, Any], choices[0])
        message = first.get("message")
        if not isinstance(message, dict):
            raise ValueError("OpenAI-compatible response missing 'message'")
        content = cast(dict[str, Any], message).get("content")
        if not isinstance(content, str):
            raise ValueError("OpenAI-compatible response missing string 'content'")
        return content


class GeminiRESTLLMClient:
    """Client for the Google Gemini `generateContent` REST endpoint."""

    def __init__(self, config: LLMConfig, *, client: httpx.Client | None = None) -> None:
        self.config = config
        self._client = client or httpx.Client(timeout=config.timeout_seconds)

    def complete_json(self, *, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.config.base_url.rstrip('/')}/models/{self.config.model}:generateContent"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["x-goog-api-key"] = self.config.api_key

        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.0,
            },
        }

        def _post() -> dict[str, Any]:
            resp = self._client.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.config.timeout_seconds,
            )
            resp.raise_for_status()
            return cast(dict[str, Any], resp.json())

        data = _default_retrying()(_post)
        candidates = data.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ValueError("Gemini response missing 'candidates'")
        first = cast(dict[str, Any], candidates[0])
        content = first.get("content")
        if not isinstance(content, dict):
            raise ValueError("Gemini response missing 'content'")
        parts = cast(dict[str, Any], content).get("parts")
        if not isinstance(parts, list) or not parts:
            raise ValueError("Gemini response missing 'parts'")
        text = cast(dict[str, Any], parts[0]).get("text")
        if not isinstance(text, str):
            raise ValueError("Gemini response missing string 'text'")
        return text


class FallbackLLMClient:
    """Rotates across an ordered sequence of LLM clients on exception."""

    def __init__(self, clients: Sequence[LLMClient]) -> None:
        if not clients:
            raise ValueError("FallbackLLMClient requires at least one client")
        self.clients: list[LLMClient] = list(clients)

    def complete_json(self, *, system_prompt: str, user_prompt: str) -> str:
        last_exc: Exception | None = None
        for client in self.clients:
            try:
                return client.complete_json(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
            except Exception as exc:
                last_exc = exc
        assert last_exc is not None
        raise last_exc


class MockLLMClient:
    """Deterministic offline LLM client for unit and integration tests."""

    def __init__(self, responses: Sequence[str] | str) -> None:
        if isinstance(responses, str):
            self._responses = [responses]
        else:
            if not responses:
                raise ValueError("MockLLMClient requires at least one response")
            self._responses = list(responses)
        self._index = 0
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, *, system_prompt: str, user_prompt: str) -> str:
        self.calls.append((system_prompt, user_prompt))
        response = self._responses[self._index % len(self._responses)]
        self._index += 1
        return response


def build_llm_client_from_env() -> LLMClient | None:
    """Construct an LLM client (with optional fallbacks) from environment variables.

    Reads `LLM_PROVIDER`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `GEMINI_API_KEY`,
    `GROQ_API_KEY`, and `OPENROUTER_API_KEY`. Returns `None` if explicitly disabled
    or if no provider configuration is present in the environment.
    """
    provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if provider in {"none", "disabled", "off"}:
        return None

    ollama_url = os.environ.get("OLLAMA_BASE_URL", "").strip()
    ollama_model = os.environ.get("OLLAMA_MODEL", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()

    clients_by_name: dict[str, LLMClient] = {}

    if provider == "ollama" or ollama_url or ollama_model:
        clients_by_name["ollama"] = OpenAICompatLLMClient(
            LLMConfig(
                provider="ollama",
                model=ollama_model or DEFAULT_OLLAMA_MODEL,
                base_url=ollama_url or DEFAULT_OLLAMA_BASE_URL,
            )
        )

    if gemini_key:
        clients_by_name["gemini"] = GeminiRESTLLMClient(
            LLMConfig(
                provider="gemini",
                model=os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
                or DEFAULT_GEMINI_MODEL,
                base_url=os.environ.get("GEMINI_BASE_URL", DEFAULT_GEMINI_BASE_URL).strip()
                or DEFAULT_GEMINI_BASE_URL,
                api_key=gemini_key,
            )
        )

    if groq_key:
        clients_by_name["groq"] = OpenAICompatLLMClient(
            LLMConfig(
                provider="openai_compat",
                model=os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip()
                or DEFAULT_GROQ_MODEL,
                base_url=os.environ.get("GROQ_BASE_URL", DEFAULT_GROQ_BASE_URL).strip()
                or DEFAULT_GROQ_BASE_URL,
                api_key=groq_key,
            )
        )

    if openrouter_key:
        clients_by_name["openrouter"] = OpenAICompatLLMClient(
            LLMConfig(
                provider="openai_compat",
                model=os.environ.get("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip()
                or DEFAULT_OPENROUTER_MODEL,
                base_url=os.environ.get("OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_BASE_URL).strip()
                or DEFAULT_OPENROUTER_BASE_URL,
                api_key=openrouter_key,
            )
        )

    if not clients_by_name:
        return None

    ordered: list[LLMClient] = []
    if provider and provider in clients_by_name:
        ordered.append(clients_by_name.pop(provider))
    ordered.extend(clients_by_name.values())

    if len(ordered) == 1:
        return ordered[0]
    return FallbackLLMClient(ordered)
