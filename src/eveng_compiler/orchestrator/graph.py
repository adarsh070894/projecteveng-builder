"""LangGraph workflow definition.

Pipeline: Parse → Compile → Validate Schema → Deploy → Validate → Analyze
"""

from __future__ import annotations

import operator
from typing import Annotated, Any

from langgraph.graph import END, StateGraph

from eveng_compiler.orchestrator.context import set_context
from eveng_compiler.orchestrator.nodes import (
    analyze_failures,
    compile_topology,
    deploy_topology,
    parse_intent,
    should_analyze,
    should_continue,
    should_validate,
    validate_deployment,
    validate_schema,
)


def _replace(a: Any, b: Any) -> Any:
    """Reducer that keeps existing value if update is None."""
    return b if b is not None else a


class WorkflowStateSchema:
    """State schema with merge-friendly reducers."""
    prompt: Annotated[str, _replace]
    vendor: Annotated[str, _replace]
    dry_run: Annotated[bool, _replace]
    validate: Annotated[bool, _replace]
    auto_start: Annotated[bool, _replace]
    status: Annotated[str, _replace]
    intent: Annotated[Any, _replace]
    topology: Annotated[Any, _replace]
    protocol_configs: Annotated[dict, _replace]
    deployment_result: Annotated[Any, _replace]
    validation_results: Annotated[list, _replace]
    errors: Annotated[list, _replace]
    current_step: Annotated[str, _replace]
    remediation_attempts: Annotated[int, _replace]
    max_remediation_attempts: Annotated[int, _replace]


def create_workflow() -> StateGraph:
    workflow = StateGraph(dict)

    workflow.add_node("parse", parse_intent)
    workflow.add_node("compile", compile_topology)
    workflow.add_node("validate_schema", validate_schema)
    workflow.add_node("deploy", deploy_topology)
    workflow.add_node("validate_deployment", validate_deployment)
    workflow.add_node("analyze_failures", analyze_failures)

    workflow.set_entry_point("parse")

    workflow.add_conditional_edges(
        "parse", should_continue, {"continue": "compile", "end": END},
    )
    workflow.add_conditional_edges(
        "compile", should_continue, {"continue": "validate_schema", "end": END},
    )
    workflow.add_conditional_edges(
        "validate_schema", should_continue, {"continue": "deploy", "end": END},
    )
    workflow.add_conditional_edges(
        "deploy", should_validate, {"validate": "validate_deployment", "end": END},
    )
    workflow.add_conditional_edges(
        "validate_deployment", should_analyze, {"analyze": "analyze_failures", "end": END},
    )
    workflow.add_edge("analyze_failures", END)

    return workflow


async def run_workflow(
    prompt: str,
    llm: Any,
    eveng: Any,
    settings: Any,
    vendor: str = "cisco_ios",
    dry_run: bool = False,
    validate: bool = True,
    platform: str = "eveng",
) -> dict[str, Any]:
    set_context(llm=llm, eveng=eveng, settings=settings)

    initial_state = {
        "prompt": prompt,
        "vendor": vendor,
        "platform": platform,
        "dry_run": dry_run,
        "validate": validate,
        "auto_start": True,
        "status": "pending",
        "intent": None,
        "topology": None,
        "protocol_configs": {},
        "deployment_result": None,
        "validation_results": [],
        "errors": [],
        "current_step": "",
        "remediation_attempts": 0,
        "max_remediation_attempts": 3,
    }

    # Run nodes sequentially to maintain full state across steps
    state = dict(initial_state)

    from eveng_compiler.orchestrator.nodes import (
        parse_intent as _parse,
        compile_topology as _compile,
        validate_schema as _validate_s,
        deploy_topology as _deploy,
        validate_deployment as _validate_d,
        analyze_failures as _analyze,
    )

    # Parse
    updates = await _parse(state)
    state.update(updates)
    if should_continue(state) == "end":
        return state

    # Compile
    updates = await _compile(state)
    state.update(updates)
    if should_continue(state) == "end":
        return state

    # Validate schema
    updates = await _validate_s(state)
    state.update(updates)
    if should_continue(state) == "end":
        return state

    # Deploy
    updates = await _deploy(state)
    state.update(updates)

    # Validate deployment
    if should_validate(state) == "validate":
        updates = await _validate_d(state)
        state.update(updates)

        # Analyze failures
        if should_analyze(state) == "analyze":
            updates = await _analyze(state)
            state.update(updates)

    return state
