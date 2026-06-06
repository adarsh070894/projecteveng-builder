"""LLM provider factory with lazy-loading registry."""

from __future__ import annotations

from typing import Callable, TYPE_CHECKING

from eveng_compiler.config import LLMProviderType
from eveng_compiler.llm.base import LLMError, LLMProvider

if TYPE_CHECKING:
    from eveng_compiler.config import Settings


class LLMProviderFactory:
    """Creates LLM providers based on configuration.

    Providers are registered as lazy factory callables so missing SDKs
    don't crash the app at import time.
    """

    _registry: dict[LLMProviderType, Callable[..., LLMProvider]] = {}

    @classmethod
    def register_provider(
        cls, provider_type: LLMProviderType, factory: Callable[..., LLMProvider]
    ) -> None:
        cls._registry[provider_type] = factory

    @classmethod
    def create_provider(cls, settings: Settings) -> LLMProvider:
        if not cls._registry:
            cls._register_defaults()

        provider_type = settings.llm_provider
        if provider_type not in cls._registry:
            available = ", ".join(p.value for p in cls._registry)
            raise LLMError(
                f"Unknown LLM provider: {provider_type.value}. "
                f"Available: {available}"
            )

        factory = cls._registry[provider_type]
        try:
            return factory(settings)
        except LLMError:
            raise
        except ImportError as e:
            raise LLMError(
                f"Cannot create {provider_type.value} provider: {e}. "
                f"Install the required package."
            ) from e

    @classmethod
    def _register_defaults(cls) -> None:
        cls.register_provider(LLMProviderType.CLAUDE, _create_claude)
        cls.register_provider(LLMProviderType.OPENAI, _create_openai)
        cls.register_provider(LLMProviderType.OLLAMA, _create_ollama)

    @classmethod
    def list_providers(cls) -> list[str]:
        if not cls._registry:
            cls._register_defaults()
        return [p.value for p in cls._registry]


def _create_claude(settings: Settings) -> LLMProvider:
    from eveng_compiler.llm.claude_provider import ClaudeProvider

    api_key = settings.anthropic_api_key.get_secret_value()
    if not api_key:
        raise LLMError("ANTHROPIC_API_KEY not set. Set ETC_ANTHROPIC_API_KEY env var.")
    return ClaudeProvider(
        api_key=api_key,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )


def _create_openai(settings: Settings) -> LLMProvider:
    from eveng_compiler.llm.openai_provider import OpenAIProvider

    api_key = settings.openai_api_key.get_secret_value()
    if not api_key:
        raise LLMError("OPENAI_API_KEY not set. Set ETC_OPENAI_API_KEY env var.")
    return OpenAIProvider(
        api_key=api_key,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )


def _create_ollama(settings: Settings) -> LLMProvider:
    from eveng_compiler.llm.ollama_provider import OllamaProvider

    return OllamaProvider(
        base_url=settings.ollama_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )
