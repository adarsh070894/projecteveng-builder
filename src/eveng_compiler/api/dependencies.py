"""FastAPI dependency injection."""

from __future__ import annotations

from functools import lru_cache

from eveng_compiler.config import Settings, get_settings
from eveng_compiler.eveng.client import EVENGClient
from eveng_compiler.llm.base import LLMProvider
from eveng_compiler.llm.factory import LLMProviderFactory


@lru_cache
def get_cached_settings() -> Settings:
    return get_settings()


_llm_provider: LLMProvider | None = None


async def get_llm() -> LLMProvider:
    global _llm_provider
    if _llm_provider is None:
        settings = get_cached_settings()
        _llm_provider = LLMProviderFactory.create_provider(settings)
    return _llm_provider


async def get_eveng() -> EVENGClient:
    """Create a fresh EVE-NG client per request. No caching — avoids session conflicts."""
    settings = get_cached_settings()
    return EVENGClient.from_settings(settings)


async def shutdown_clients() -> None:
    global _llm_provider
    if _llm_provider and hasattr(_llm_provider, "close"):
        await _llm_provider.close()
    _llm_provider = None
