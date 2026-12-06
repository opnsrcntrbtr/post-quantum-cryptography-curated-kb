"""Offline unit tests for LLM client abstractions and retry/fallback behavior."""

from __future__ import annotations

import json
from typing import cast

import httpx
import pytest
import respx

from pqc_kb.llm import (
    FallbackLLMClient,
    GeminiRESTLLMClient,
    LLMConfig,
    MockLLMClient,
    OpenAICompatLLMClient,
    build_llm_client_from_env,
)


def test_openai_compat_client_success_and_auth_header() -> None:
    config = LLMConfig(
        provider="openai_compat",
        model="llama-3.3-70b-versatile",
        base_url="https://api.groq.com/openai/v1",
        api_key="test-groq-key",
    )
    with respx.mock(assert_all_called=True) as mock_router:
        route = mock_router.post("https://api.groq.com/openai/v1/chat/completions").mock(
            return_value=httpx.Response(
                200,
                json={"choices": [{"message": {"content": '{"status": "ok"}'}}]},
            )
        )
        client = OpenAICompatLLMClient(config)
        result = client.complete_json(system_prompt="sys", user_prompt="usr")

    assert result == '{"status": "ok"}'
    assert route.called
    sent_req = cast(httpx.Request, route.calls[0].request)
    assert sent_req.headers["Authorization"] == "Bearer test-groq-key"
    body = json.loads(sent_req.content)
    assert body["model"] == "llama-3.3-70b-versatile"
    assert body["response_format"] == {"type": "json_object"}


def test_openai_compat_retries_on_429_and_5xx() -> None:
    config = LLMConfig(
        provider="ollama",
        model="llama3.2",
        base_url="http://localhost:11434/v1",
    )
    with respx.mock(assert_all_called=True) as mock_router:
        route = mock_router.post("http://localhost:11434/v1/chat/completions").mock(
            side_effect=[
                httpx.Response(429, json={"error": "rate_limit"}),
                httpx.Response(503, json={"error": "unavailable"}),
                httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]}),
            ]
        )
        client = OpenAICompatLLMClient(config)
        result = client.complete_json(system_prompt="s", user_prompt="u")

    assert result == '{"ok": true}'
    assert route.call_count == 3


def test_openai_compat_does_not_retry_on_400() -> None:
    config = LLMConfig(
        provider="ollama",
        model="llama3.2",
        base_url="http://localhost:11434/v1",
    )
    with respx.mock(assert_all_called=True) as mock_router:
        route = mock_router.post("http://localhost:11434/v1/chat/completions").mock(
            return_value=httpx.Response(400, json={"error": "bad_request"})
        )
        client = OpenAICompatLLMClient(config)
        with pytest.raises(httpx.HTTPStatusError):
            client.complete_json(system_prompt="s", user_prompt="u")

    assert route.call_count == 1


def test_gemini_rest_client_success_and_retry() -> None:
    config = LLMConfig(
        provider="gemini",
        model="gemini-2.5-flash",
        base_url="https://generativelanguage.googleapis.com/v1beta",
        api_key="test-gem-key",
    )
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    )
    with respx.mock(assert_all_called=True) as mock_router:
        route = mock_router.post(endpoint).mock(
            side_effect=[
                httpx.Response(429, json={"error": "quota"}),
                httpx.Response(
                    200,
                    json={
                        "candidates": [
                            {"content": {"parts": [{"text": '{"claims": []}'}]}}
                        ]
                    },
                ),
            ]
        )
        client = GeminiRESTLLMClient(config)
        result = client.complete_json(system_prompt="sys", user_prompt="usr")

    assert result == '{"claims": []}'
    assert route.call_count == 2
    sent_req = cast(httpx.Request, route.calls[0].request)
    assert sent_req.headers["x-goog-api-key"] == "test-gem-key"
    body = json.loads(sent_req.content)
    assert body["generationConfig"]["responseMimeType"] == "application/json"


def test_fallback_and_mock_llm_clients() -> None:
    class FailingClient:
        def complete_json(self, *, system_prompt: str, user_prompt: str) -> str:
            raise RuntimeError("primary failed")

    mock = MockLLMClient(['{"step": 1}', '{"step": 2}'])
    fallback = FallbackLLMClient([FailingClient(), mock])

    assert fallback.complete_json(system_prompt="s1", user_prompt="u1") == '{"step": 1}'
    assert fallback.complete_json(system_prompt="s2", user_prompt="u2") == '{"step": 2}'
    assert mock.calls == [("s1", "u1"), ("s2", "u2")]

    with pytest.raises(RuntimeError, match="primary failed"):
        FallbackLLMClient([FailingClient()]).complete_json(system_prompt="s", user_prompt="u")

    with pytest.raises(ValueError):
        FallbackLLMClient([])
    with pytest.raises(ValueError):
        MockLLMClient([])


def test_build_llm_client_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "LLM_PROVIDER",
        "OLLAMA_BASE_URL",
        "OLLAMA_MODEL",
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "OPENROUTER_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    assert build_llm_client_from_env() is None

    monkeypatch.setenv("LLM_PROVIDER", "none")
    assert build_llm_client_from_env() is None

    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    client = build_llm_client_from_env()
    assert isinstance(client, OpenAICompatLLMClient)

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "gem-key")
    monkeypatch.setenv("GROQ_API_KEY", "groq-key")
    fb_client = build_llm_client_from_env()
    assert isinstance(fb_client, FallbackLLMClient)
    assert isinstance(fb_client.clients[0], GeminiRESTLLMClient)
    assert len(fb_client.clients) == 2
