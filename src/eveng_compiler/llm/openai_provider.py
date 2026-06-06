"""OpenAI LLM provider."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from eveng_compiler.llm.base import LLMError, LLMProvider

T = TypeVar("T", bound=BaseModel)


class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> None:
        try:
            import openai
        except ImportError:
            raise LLMError("openai package not installed. Run: pip install openai")

        self._client = openai.AsyncOpenAI(api_key=api_key)
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens

    @property
    def provider_name(self) -> str:
        return "openai"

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
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature if temperature is not None else self._temperature,
                max_tokens=max_tokens or self._max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            if "openai" in type(e).__module__:
                raise LLMError(f"OpenAI API error: {e}") from e
            raise

    async def generate_structured(
        self,
        prompt: str,
        response_model: type[T],
        system_prompt: str | None = None,
    ) -> T:
        try:
            messages = []
            sys = system_prompt or "You are a precise JSON generator. Output only valid JSON."
            messages.append({"role": "system", "content": sys})

            structured_prompt = self._build_structured_prompt(prompt, response_model)
            messages.append({"role": "user", "content": structured_prompt})

            response = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=self._temperature,
                max_tokens=self._max_tokens,
                response_format={"type": "json_object"},
            )
            text = response.choices[0].message.content or ""
            return self._parse_structured_response(text, response_model)
        except LLMError:
            raise
        except Exception as e:
            raise LLMError(f"OpenAI structured generation failed: {e}") from e

    async def health_check(self) -> bool:
        try:
            await self._client.models.list()
            return True
        except Exception:
            return False
