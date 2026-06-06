"""Claude (Anthropic) LLM provider."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from eveng_compiler.llm.base import LLMError, LLMProvider

T = TypeVar("T", bound=BaseModel)


class ClaudeProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> None:
        try:
            import anthropic
        except ImportError:
            raise LLMError("anthropic package not installed. Run: pip install anthropic")

        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens

    @property
    def provider_name(self) -> str:
        return "claude"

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
            kwargs: dict = {
                "model": self._model,
                "max_tokens": max_tokens or self._max_tokens,
                "temperature": temperature if temperature is not None else self._temperature,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system_prompt:
                kwargs["system"] = system_prompt

            response = await self._client.messages.create(**kwargs)
            return response.content[0].text
        except Exception as e:
            if "anthropic" in type(e).__module__:
                raise LLMError(f"Claude API error: {e}") from e
            raise

    async def generate_structured(
        self,
        prompt: str,
        response_model: type[T],
        system_prompt: str | None = None,
    ) -> T:
        structured_prompt = self._build_structured_prompt(prompt, response_model)
        sys = system_prompt or "You are a precise JSON generator. Output only valid JSON."
        text = await self.generate(structured_prompt, system_prompt=sys)
        return self._parse_structured_response(text, response_model)

    async def health_check(self) -> bool:
        try:
            await self._client.messages.create(
                model=self._model,
                max_tokens=1,
                messages=[{"role": "user", "content": "ping"}],
            )
            return True
        except Exception:
            return False
