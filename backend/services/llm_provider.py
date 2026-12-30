"""LLM provider abstraction: a common interface for Gemini (remote) and Ollama (local).

``GeminiLLMService`` (existing) and ``OllamaLLMService`` both expose the same
``generate(...) -> LLMResponse`` method, so every service that already depends on
``get_llm_service()`` works unchanged with either provider.

Privacy: when ``LOCAL_ONLY`` is enabled the factory never instantiates the Gemini
client, so no dataset content can leave the machine through the LLM layer.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, Protocol, runtime_checkable
from urllib.parse import urlparse

import httpx

from backend.config.settings import Settings, get_settings
from backend.services.llm_service import LLMResponse, _valid_response

logger = logging.getLogger(__name__)

SUPPORTED_PROVIDERS = ("gemini", "ollama")


@runtime_checkable
class LLMProvider(Protocol):
    """Minimal contract every LLM backend must satisfy."""

    provider_name: str
    is_local: bool
    model: str

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        max_output_tokens: Optional[int] = None,
        response_mime_type: Optional[str] = None,
    ) -> LLMResponse: ...

    def test_connectivity(self) -> Dict[str, Any]: ...


class OllamaLLMService:
    """Local inference through the Ollama HTTP API (no data leaves the machine)."""

    provider_name = "ollama"
    is_local = True

    def __init__(
        self,
        settings: Optional[Settings] = None,
        client: Optional[httpx.Client] = None,
    ):
        self.settings = settings or get_settings()
        llm = self.settings.llm
        self.base_url = llm.ollama_base_url.rstrip("/")
        self.model = llm.ollama_model
        self.timeout = float(llm.ollama_timeout_seconds)
        self.temperature = llm.temperature
        self.max_output_tokens = llm.max_output_tokens
        self._client = client

    def _http(self) -> httpx.Client:
        if self._client is None:
            is_loopback = (urlparse(self.base_url).hostname or "").lower() in {
                "127.0.0.1",
                "localhost",
                "::1",
            }
            self._client = httpx.Client(timeout=self.timeout, trust_env=not is_loopback)
        return self._client

    def list_models(self) -> list[str]:
        response = self._http().get(f"{self.base_url}/api/tags", timeout=5.0)
        response.raise_for_status()
        return [item.get("name", "") for item in response.json().get("models", [])]

    def test_connectivity(self) -> Dict[str, Any]:
        started = time.perf_counter()
        try:
            models = self.list_models()
        except Exception as error:
            return {
                "success": False,
                "model": None,
                "duration_seconds": round(time.perf_counter() - started, 3),
                "error_code": "OLLAMA_UNAVAILABLE",
                "error": type(error).__name__,
                "available_models": [],
            }
        wanted = self.model.split(":")[0]
        present = any(name == self.model or name.split(":")[0] == wanted for name in models)
        return {
            "success": present,
            "model": self.model if present else None,
            "duration_seconds": round(time.perf_counter() - started, 3),
            "error_code": None if present else "OLLAMA_MODEL_MISSING",
            "error": None if present else "model not pulled",
            "available_models": models,
        }

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: Optional[float] = None,
        max_output_tokens: Optional[int] = None,
        response_mime_type: Optional[str] = None,
    ) -> LLMResponse:
        started = time.perf_counter()
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature if temperature is None else temperature,
                "num_predict": max_output_tokens or self.max_output_tokens,
            },
        }
        if response_mime_type == "application/json":
            payload["format"] = "json"

        def failure(code: str, status: Optional[int] = None) -> LLMResponse:
            logger.warning("Local LLM request failed: category=%s status=%s", code, status)
            return LLMResponse(
                text="",
                model=None,
                success=False,
                error=code,
                duration_seconds=time.perf_counter() - started,
                error_code=code,
                provider_status=status,
                attempted_models=(self.model,),
                attempt_count=1,
            )

        try:
            response = self._http().post(f"{self.base_url}/api/chat", json=payload)
        except httpx.TimeoutException:
            return failure("OLLAMA_TIMEOUT")
        except httpx.HTTPError:
            return failure("OLLAMA_UNAVAILABLE")

        if response.status_code == 404:
            return failure("OLLAMA_MODEL_MISSING", 404)
        if response.status_code >= 400:
            return failure("OLLAMA_ERROR", response.status_code)

        try:
            body = response.json()
            text = (body.get("message") or {}).get("content", "") or ""
        except ValueError:
            return failure("LLM_INVALID_RESPONSE")

        if not _valid_response(text, response_mime_type):
            return failure("LLM_INVALID_RESPONSE")

        return LLMResponse(
            text=text,
            model=self.model,
            success=True,
            finish_reason=body.get("done_reason"),
            usage={
                "prompt_tokens": body.get("prompt_eval_count"),
                "completion_tokens": body.get("eval_count"),
            },
            duration_seconds=time.perf_counter() - started,
            attempted_models=(self.model,),
            attempt_count=1,
        )


def provider_summary(settings: Optional[Settings] = None) -> Dict[str, Any]:
    """Non-sensitive description of the active AI configuration (no keys, no URLs with credentials)."""
    active = settings or get_settings()
    llm = active.llm
    provider = llm.effective_provider
    return {
        "provider": provider,
        "local": provider == "ollama",
        "local_only": llm.local_only,
        "model": llm.ollama_model if provider == "ollama" else llm.model,
        "configured": (
            True if provider == "ollama" else bool(llm.api_key and llm.api_key.strip())
        ),
    }
