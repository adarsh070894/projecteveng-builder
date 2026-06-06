"""Shared runtime context for orchestrator nodes."""

from __future__ import annotations

from typing import Any


class WorkflowContext:
    """Holds references to LLM, EVE-NG client, and settings for the current workflow run."""

    llm: Any = None
    eveng: Any = None
    settings: Any = None


_ctx = WorkflowContext()


def set_context(llm: Any, eveng: Any, settings: Any) -> None:
    _ctx.llm = llm
    _ctx.eveng = eveng
    _ctx.settings = settings


def get_context() -> WorkflowContext:
    return _ctx
