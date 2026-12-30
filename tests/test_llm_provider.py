"""Tests for the LLMProvider abstraction, Ollama adapter, and LOCAL_ONLY privacy mode."""

from __future__ import annotations

import json

import httpx
import pytest

from backend.config.settings import LLMSettings, Settings
from backend.services.llm_provider import OllamaLLMService, provider_summary
from backend.services.llm_service import GeminiLLMService, get_llm_service


def test_local_only_forces_ollama_over_gemini():
    settings = Settings(
        llm=LLMSettings(
            provider="gemini",
            api_key="dummy-key",
            local_only=True,
            ollama_model="qwen2.5:3b-instruct",
        )
    )
    assert settings.llm.effective_provider == "ollama"

    service = get_llm_service(settings=settings)
    assert isinstance(service, OllamaLLMService)
    assert service.is_local is True
    assert service.provider_name == "ollama"

    summary = provider_summary(settings)
    assert summary["provider"] == "ollama"
    assert summary["local"] is True
    assert summary["local_only"] is True
    assert "dummy-key" not in json.dumps(summary)


def test_gemini_provider_selected_when_not_local_only():
    settings = Settings(
        llm=LLMSettings(
            provider="gemini",
            api_key="dummy-key",
            local_only=False,
        )
    )
    service = get_llm_service(settings=settings)
    assert isinstance(service, GeminiLLMService)
    assert service.is_local is False


def test_ollama_generate_and_connectivity_with_mock_http():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "qwen2.5:3b-instruct"}]},
            )
        if request.url.path == "/api/chat":
            return httpx.Response(
                200,
                json={
                    "message": {"content": '{"status":"success","sql":"SELECT 1","explanation":"ok"}'},
                    "done_reason": "stop",
                    "prompt_eval_count": 20,
                    "eval_count": 12,
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    settings = Settings(llm=LLMSettings(provider="ollama", local_only=True))
    ollama = OllamaLLMService(settings=settings, client=client)

    conn = ollama.test_connectivity()
    assert conn["success"] is True
    assert conn["model"] == "qwen2.5:3b-instruct"

    res = ollama.generate("Count rows", response_mime_type="application/json")
    assert res.success is True
    assert json.loads(res.text)["status"] == "success"


def test_ollama_connection_error_returns_clean_error_code():
    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    client = httpx.Client(transport=httpx.MockTransport(failing_handler))
    settings = Settings(llm=LLMSettings(provider="ollama", local_only=True))
    ollama = OllamaLLMService(settings=settings, client=client)

    res = ollama.generate("Count rows")
    assert res.success is False
    assert res.error_code == "OLLAMA_UNAVAILABLE"

    with pytest.raises(ValueError):
        get_llm_service(settings=Settings(llm=LLMSettings(provider="unknown", local_only=False)))


def test_ollama_loopback_bypasses_env_proxy():
    local = OllamaLLMService(
        settings=Settings(llm=LLMSettings(ollama_base_url="http://127.0.0.1:11434"))
    )
    assert local._http()._trust_env is False

    remote = OllamaLLMService(
        settings=Settings(llm=LLMSettings(ollama_base_url="http://ollama.internal:11434"))
    )
    assert remote._http()._trust_env is True
