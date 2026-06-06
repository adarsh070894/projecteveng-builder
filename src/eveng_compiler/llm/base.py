"""Abstract LLM provider interface."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Base exception for LLM provider errors."""


class LLMProvider(ABC):
    """Abstract interface for LLM providers.

    All providers must implement this interface. The rest of the system
    depends only on this abstraction, never on a concrete provider.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        ...

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Generate a free-form text response."""

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        response_model: type[T],
        system_prompt: str | None = None,
    ) -> T:
        """Generate a response conforming to a Pydantic model schema."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True if the provider is reachable and functional."""

    @staticmethod
    def _build_structured_prompt(prompt: str, response_model: type[T]) -> str:
        schema = response_model.model_json_schema()
        return (
            f"{prompt}\n\n"
            f"You MUST respond with valid JSON conforming to this schema:\n"
            f"```json\n{json.dumps(schema, indent=2)}\n```\n"
            f"Respond ONLY with the JSON object, no other text."
        )

    @staticmethod
    def _parse_structured_response(text: str, response_model: type[T]) -> T:
        cleaned = text.strip()
        fence_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
        if fence_match:
            cleaned = fence_match.group(1).strip()

        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start >= 0 and end > start:
            cleaned = cleaned[start:end]

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise LLMError(f"Failed to parse LLM response as JSON: {e}\nResponse: {text[:500]}")

        try:
            return response_model.model_validate(data)
        except Exception as e:
            raise LLMError(f"LLM response does not match schema: {e}")
