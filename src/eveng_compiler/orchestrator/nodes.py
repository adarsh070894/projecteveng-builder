"""LangGraph workflow node functions.

Each function represents a stage in the deployment pipeline.
They receive the state dict and return updates.
"""

from __future__ import annotations

import logging
from typing import Any

from eveng_compiler.models.deployment import DeploymentStatus, ValidationStatus
from eveng_compiler.orchestrator.context import get_context

logger = logging.getLogger(__name__)


async def parse_intent(state: dict[str, Any]) -> dict[str, Any]:
    from eveng_compiler.parser.nl_parser import NLParser
    from eveng_compiler.models.vendor import VendorPlatform

    logger.info("Parsing natural language intent")
    ctx = get_context()
    parser = NLParser(ctx.llm)

    try:
        vendor = VendorPlatform(state.get("vendor", "cisco_ios"))
        intent = await parser.parse(state["prompt"], default_vendor=vendor)
        return {
            "intent": intent,
            "status": DeploymentStatus.PARSING.value,
            "current_step": "Intent parsed successfully",
        }
    except Exception as e:
        logger.error("Parse failed: %s", e)
        return {
            "errors": state.get("errors", []) + [f"Parse error: {e}"],
            "status": DeploymentStatus.FAILED.value,
            "current_step": "Parse failed",
        }


async def compile_topology(state: dict[str, Any]) -> dict[str, Any]:
    from eveng_compiler.compiler.topology_compiler import TopologyCompiler

    intent = state.get("intent")
    if not intent:
        return {
            "errors": state.get("errors", []) + ["No intent to compile"],
            "status": DeploymentStatus.FAILED.value,
        }

    logger.info("Compiling topology")
    try:
        compiler = TopologyCompiler()
        topology = compiler.compile(intent)
        return {
            "topology": topology,
            "protocol_configs": {k: v.model_dump() for k, v in compiler.protocol_configs.items()},
            "status": DeploymentStatus.COMPILING.value,
            "current_step": f"Compiled: {len(topology.nodes)} nodes, {len(topology.links)} links",
        }
    except Exception as e:
        logger.error("Compile failed: %s", e)
        return {
            "errors": state.get("errors", []) + [f"Compile error: {e}"],
            "status": DeploymentStatus.FAILED.value,
        }


async def validate_schema(state: dict[str, Any]) -> dict[str, Any]:
    topology = state.get("topology")
    if not topology:
        return {
            "errors": state.get("errors", []) + ["No topology to validate"],
            "status": DeploymentStatus.FAILED.value,
        }

    logger.info("Validating topology schema")
    errors = []

    if not topology.nodes:
        errors.append("Topology has no nodes")
    if not topology.links:
        errors.append("Topology has no links")

    for node in topology.nodes:
        if not node.startup_config:
            errors.append(f"Node {node.name} has no configuration")
        if not node.loopback:
            errors.append(f"Node {node.name} has no loopback address")

    for link in topology.links:
        if not topology.get_node(link.source_node):
            errors.append(f"Link references unknown node: {link.source_node}")
        if not topology.get_node(link.target_node):
            errors.append(f"Link references unknown node: {link.target_node}")

    if errors:
        return {
            "errors": state.get("errors", []) + errors,
            "status": DeploymentStatus.FAILED.value,
            "current_step": "Schema validation failed",
        }

    return {
        "status": DeploymentStatus.VALIDATING_SCHEMA.value,
        "current_step": "Schema validated",
    }


async def deploy_topology(state: dict[str, Any]) -> dict[str, Any]:
    topology = state.get("topology")
    if not topology:
        return {
            "errors": state.get("errors", []) + ["No topology to deploy"],
            "status": DeploymentStatus.FAILED.value,
        }

    ctx = get_context()
    platform = state.get("platform", ctx.settings.platform)
    dry_run = state.get("dry_run", False)

    if platform == "cml":
        from eveng_compiler.cml.client import CMLClient
        from eveng_compiler.cml.deployer import CMLDeployer

        logger.info("Deploying topology to CML")
        cml = CMLClient(
            host=ctx.settings.cml_host,
            port=ctx.settings.cml_port,
            username=ctx.settings.cml_username,
            password=ctx.settings.cml_password.get_secret_value(),
            verify_ssl=ctx.settings.cml_verify_ssl,
        )
        await cml.authenticate()
        deployer = CMLDeployer(
            cml=cml,
            startup_wait=ctx.settings.deploy_startup_wait,
            convergence_wait=ctx.settings.deploy_convergence_wait,
        )
    else:
        from eveng_compiler.deployer.deployer import Deployer
        logger.info("Deploying topology to EVE-NG")
        deployer = Deployer(
            eveng=ctx.eveng,
            startup_wait=ctx.settings.deploy_startup_wait,
            convergence_wait=ctx.settings.deploy_convergence_wait,
        )

    result = await deployer.deploy(topology, dry_run=dry_run)

    return {
        "deployment_result": result,
        "topology": topology,
        "status": result.status.value,
        "current_step": "Deployed" if result.success else "Deployment failed",
    }


async def validate_deployment(state: dict[str, Any]) -> dict[str, Any]:
    from eveng_compiler.validator.validator import ValidationEngine
    from eveng_compiler.models.protocols import ProtocolConfig

    topology = state.get("topology")
    if not topology or not state.get("validate", True):
        return {"current_step": "Validation skipped"}

    deployment_result = state.get("deployment_result")
    if not deployment_result or not deployment_result.success:
        return {"current_step": "Skipping validation — deployment failed"}

    ctx = get_context()
    validator = ValidationEngine(
        eveng_host=ctx.settings.eveng_host,
        username=ctx.settings.eveng_username,
        password=ctx.settings.eveng_password.get_secret_value(),
    )

    protocol_configs = {}
    for name, pc_data in state.get("protocol_configs", {}).items():
        if isinstance(pc_data, dict):
            protocol_configs[name] = ProtocolConfig.model_validate(pc_data)
        else:
            protocol_configs[name] = pc_data

    logger.info("Running post-deployment validation")
    results = await validator.validate_topology(topology, protocol_configs)

    passed = sum(1 for r in results if r.status == ValidationStatus.PASS)
    failed = sum(1 for r in results if r.status == ValidationStatus.FAIL)

    return {
        "validation_results": results,
        "current_step": f"Validation: {passed} passed, {failed} failed",
    }


async def analyze_failures(state: dict[str, Any]) -> dict[str, Any]:
    validation_results = state.get("validation_results", [])
    failures = [r for r in validation_results if r.status == ValidationStatus.FAIL]

    if not failures:
        return {"current_step": "No failures to analyze"}

    ctx = get_context()

    failure_summary = "\n".join(
        f"- {f.check_name}: {f.details} (expected={f.expected}, actual={f.actual})"
        for f in failures
    )

    analysis_prompt = (
        f"Analyze these network deployment validation failures and suggest remediation:\n\n"
        f"{failure_summary}\n\n"
        f"For each failure, provide:\n"
        f"1. Probable cause\n"
        f"2. Suggested fix\n"
        f"3. Whether it might be a timing issue (convergence not complete)"
    )

    try:
        analysis = await ctx.llm.generate(analysis_prompt)
        return {
            "current_step": f"Analysis complete: {len(failures)} failures analyzed",
            "errors": state.get("errors", []) + [
                f"Validation failures analyzed. {analysis[:500]}"
            ],
        }
    except Exception as e:
        return {
            "current_step": "Failure analysis failed",
            "errors": state.get("errors", []) + [f"Analysis error: {e}"],
        }


def should_validate(state: dict[str, Any]) -> str:
    if not state.get("validate", True):
        return "end"
    result = state.get("deployment_result")
    if result and not result.success:
        return "end"
    return "validate"


def should_analyze(state: dict[str, Any]) -> str:
    results = state.get("validation_results", [])
    failures = [r for r in results if r.status == ValidationStatus.FAIL]
    if failures and state.get("remediation_attempts", 0) < state.get("max_remediation_attempts", 3):
        return "analyze"
    return "end"


def should_continue(state: dict[str, Any]) -> str:
    if state.get("status") == DeploymentStatus.FAILED.value:
        return "end"
    if state.get("errors"):
        return "end"
    return "continue"
