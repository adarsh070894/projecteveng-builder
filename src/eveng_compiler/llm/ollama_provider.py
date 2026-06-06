"""Ollama (local) LLM provider."""

from __future__ import annotations

import json
from typing import TypeVar

import httpx
from pydantic import BaseModel

from eveng_compiler.llm.base import LLMError, LLMProvider

T = TypeVar("T", bound=BaseModel)


class OllamaProvider(LLMProvider):
    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3",
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._client = httpx.AsyncClient(base_url=self._base_url, timeout=120.0)

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._model

    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        try:
            payload: dict = {
                "model": self._model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature if temperature is not None else self._temperature,
                    "num_predict": max_tokens or self._max_tokens,
                },
            }
            if system_prompt:
                payload["system"] = system_prompt

            response = await self._client.post("/api/generate", json=payload)
            response.raise_for_status()
            return response.json()["response"]
        except httpx.HTTPError as e:
            raise LLMError(f"Ollama API error: {e}") from e
        except (KeyError, json.JSONDecodeError) as e:
            raise LLMError(f"Ollama response parsing error: {e}") from e

    async def generate_structured(
        self,
        prompt: str,
        response_model: type[T],
        system_prompt: str | None = None,
    ) -> T:
        try:
            structured_prompt = self._build_structured_prompt(prompt, response_model)
            sys = system_prompt or "You are a precise JSON generator. Output only valid JSON."

            payload = {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": sys},
                    {"role": "user", "content": structured_prompt},
                ],
                "stream": False,
                "format": "json",
                "options": {
                    "temperature": self._temperature,
                    "num_predict": self._max_tokens,
                },
            }

            response = await self._client.post("/api/chat", json=payload)
            response.raise_for_status()
            text = response.json()["message"]["content"]
            return self._parse_structured_response(text, response_model)
        except LLMError:
            raise
        except Exception as e:
            raise LLMError(f"Ollama structured generation failed: {e}") from e

    async def health_check(self) -> bool:
        try:
            response = await self._client.get("/api/tags")
            return response.status_code == 200
        except Exception:
            return False

    async def close(self) -> None:
        await self._client.aclose()
