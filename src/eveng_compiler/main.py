"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from eveng_compiler import __version__
from eveng_compiler.api.dependencies import get_cached_settings, shutdown_clients
from eveng_compiler.api.routes import router
from eveng_compiler.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level.value,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger(__name__)
    logger.info("Starting EVE-NG Topology Compiler v%s", __version__)
    logger.info("LLM provider: %s, model: %s", settings.llm_provider.value, settings.llm_model)
    logger.info("EVE-NG host: %s:%d", settings.eveng_host, settings.eveng_port)
    yield
    logger.info("Shutting down...")
    await shutdown_clients()


def create_app() -> FastAPI:
    settings = get_cached_settings()

    app = FastAPI(
        title="EVE-NG Topology Compiler",
        description="AI-powered network topology deployment platform",
        version=__version__,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router, prefix="/api/v1")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "eveng_compiler.main:app",
        host=settings.api_host,
        port=settings.api_port,
        workers=settings.api_workers,
        reload=settings.debug,
    )
