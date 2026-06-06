"""FastAPI route definitions."""

from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from eveng_compiler.api.dependencies import get_cached_settings, get_eveng, get_llm
from eveng_compiler.config import Settings
from eveng_compiler.eveng.client import EVENGClient, EVENGError
from eveng_compiler.llm.base import LLMError, LLMProvider
from eveng_compiler.models.api import (
    DeploymentStatusResponse,
    HealthResponse,
    RollbackRequest,
    TopologyRequest,
    TopologyResponse,
    ValidationReport,
)
from eveng_compiler.models.deployment import DeploymentStatus, ValidationStatus
from eveng_compiler.orchestrator.graph import run_workflow

logger = logging.getLogger(__name__)

router = APIRouter()

_deployments: dict[str, dict[str, Any]] = {}
_start_time = time.time()


@router.get("/health", response_model=HealthResponse)
async def health_check(
    settings: Settings = Depends(get_cached_settings),
) -> HealthResponse:
    eveng_ok = False
    llm_ok = False

    try:
        eveng = await get_eveng()
        eveng_ok = await eveng.health_check()
    except Exception:
        pass

    try:
        llm = await get_llm()
        llm_ok = await llm.health_check()
    except Exception:
        pass

    from eveng_compiler import __version__

    return HealthResponse(
        status="ok",
        version=__version__,
        eveng_connected=eveng_ok,
        llm_available=llm_ok,
        database_connected=False,
        uptime_seconds=time.time() - _start_time,
    )


@router.post("/topology", response_model=TopologyResponse)
async def create_topology(
    request: TopologyRequest,
    llm: LLMProvider = Depends(get_llm),
    eveng: EVENGClient = Depends(get_eveng),
    settings: Settings = Depends(get_cached_settings),
) -> TopologyResponse:
    logger.info("Topology request: %s", request.prompt[:100])

    try:
        result = await run_workflow(
            prompt=request.prompt,
            llm=llm,
            eveng=eveng,
            settings=settings,
            vendor=request.vendor.value,
            dry_run=request.dry_run,
            validate=request.run_validation,
            platform=request.platform,
        )

        deployment_result = result.get("deployment_result")
        deployment_id = deployment_result.deployment_id if deployment_result else "unknown"

        _deployments[deployment_id] = result

        topology = result.get("topology")
        topology_schema = topology.model_dump(mode="json") if topology else None

        status = DeploymentStatus(result.get("status", "failed"))
        errors = result.get("errors", [])
        if deployment_result and deployment_result.errors:
            errors = errors + deployment_result.errors

        return TopologyResponse(
            deployment_id=deployment_id,
            status=status,
            message=result.get("current_step", ""),
            lab_id=deployment_result.lab_id if deployment_result else None,
            lab_url=deployment_result.lab_url if deployment_result else None,
            topology_schema=topology_schema,
            errors=errors,
        )

    except LLMError as e:
        raise HTTPException(status_code=502, detail=f"LLM error: {e}")
    except EVENGError as e:
        raise HTTPException(status_code=502, detail=f"EVE-NG error: {e}")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Topology creation failed")
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")


@router.get("/topology/{deployment_id}", response_model=DeploymentStatusResponse)
async def get_deployment_status(deployment_id: str) -> DeploymentStatusResponse:
    if deployment_id not in _deployments:
        raise HTTPException(status_code=404, detail="Deployment not found")

    result = _deployments[deployment_id]
    deployment_result = result.get("deployment_result")
    validations = result.get("validation_results", [])

    return DeploymentStatusResponse(
        deployment_id=deployment_id,
        status=DeploymentStatus(result.get("status", "failed")),
        current_step=result.get("current_step", ""),
        nodes_created=deployment_result.nodes_deployed if deployment_result else 0,
        links_created=deployment_result.links_created if deployment_result else 0,
        configs_pushed=deployment_result.configs_pushed if deployment_result else 0,
        validations_passed=sum(1 for v in validations if v.status == ValidationStatus.PASS),
        validations_failed=sum(1 for v in validations if v.status == ValidationStatus.FAIL),
        errors=result.get("errors", []),
        logs=[],
    )


@router.get("/topology/{deployment_id}/validation", response_model=ValidationReport)
async def get_validation_report(deployment_id: str) -> ValidationReport:
    if deployment_id not in _deployments:
        raise HTTPException(status_code=404, detail="Deployment not found")

    result = _deployments[deployment_id]
    validations = result.get("validation_results", [])

    passed = sum(1 for v in validations if v.status == ValidationStatus.PASS)
    failed = sum(1 for v in validations if v.status == ValidationStatus.FAIL)
    warned = sum(1 for v in validations if v.status == ValidationStatus.WARN)
    skipped = sum(1 for v in validations if v.status == ValidationStatus.SKIP)

    overall = ValidationStatus.PASS
    if failed > 0:
        overall = ValidationStatus.FAIL
    elif warned > 0:
        overall = ValidationStatus.WARN

    return ValidationReport(
        deployment_id=deployment_id,
        overall_status=overall,
        total_checks=len(validations),
        passed=passed,
        failed=failed,
        warnings=warned,
        skipped=skipped,
        results=validations,
    )


@router.get("/topology/{deployment_id}/schema")
async def get_topology_schema(deployment_id: str) -> dict:
    if deployment_id not in _deployments:
        raise HTTPException(status_code=404, detail="Deployment not found")
    result = _deployments[deployment_id]
    topology = result.get("topology")
    if not topology:
        raise HTTPException(status_code=404, detail="No topology schema available")
    return topology.model_dump(mode="json")


@router.get("/topology/{deployment_id}/unl")
async def download_unl(deployment_id: str):
    """Download the topology as an EVE-NG .unl ZIP file."""
    if deployment_id not in _deployments:
        raise HTTPException(status_code=404, detail="Deployment not found")
    result = _deployments[deployment_id]
    topology = result.get("topology")
    if not topology:
        raise HTTPException(status_code=404, detail="No topology available")

    from fastapi.responses import Response
    from eveng_compiler.renderer.unl_generator import UNLGenerator

    generator = UNLGenerator()
    zip_data = generator.generate_zip(topology)
    filename = f"{topology.metadata.name}.zip"

    return Response(
        content=zip_data,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post("/generate/unl")
async def generate_unl(
    request: TopologyRequest,
    llm: LLMProvider = Depends(get_llm),
    settings: Settings = Depends(get_cached_settings),
):
    """Generate an EVE-NG .unl ZIP file from a natural language prompt. No deployment needed."""
    from fastapi.responses import Response
    from eveng_compiler.renderer.unl_generator import UNLGenerator
    from eveng_compiler.orchestrator.graph import run_workflow

    try:
        eveng = await get_eveng()
        result = await run_workflow(
            prompt=request.prompt,
            llm=llm,
            eveng=eveng,
            settings=settings,
            vendor=request.vendor.value,
            dry_run=True,
            validate=False,
        )

        topology = result.get("topology")
        if not topology:
            raise HTTPException(status_code=422, detail=f"Compilation failed: {result.get('errors', [])}")

        generator = UNLGenerator()
        zip_data = generator.generate_zip(topology)
        filename = f"{topology.metadata.name}.zip"

        return Response(
            content=zip_data,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    except LLMError as e:
        raise HTTPException(status_code=502, detail=f"LLM error: {e}")
    except Exception as e:
        logger.exception("UNL generation failed")
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")


@router.post("/topology/{deployment_id}/rollback")
async def rollback_deployment(
    deployment_id: str,
    request: RollbackRequest,
    eveng: EVENGClient = Depends(get_eveng),
) -> dict:
    if deployment_id not in _deployments:
        raise HTTPException(status_code=404, detail="Deployment not found")

    result = _deployments[deployment_id]
    deployment_result = result.get("deployment_result")
    if not deployment_result or not deployment_result.lab_id:
        raise HTTPException(status_code=400, detail="No lab to rollback")

    from eveng_compiler.rollback.manager import RollbackManager

    rollback_mgr = RollbackManager(eveng)
    success = await rollback_mgr.rollback_lab(deployment_result.lab_id)

    if success:
        _deployments[deployment_id]["status"] = DeploymentStatus.ROLLED_BACK.value
        return {"status": "rolled_back", "message": "Lab deleted successfully"}
    else:
        raise HTTPException(status_code=500, detail="Rollback failed")


@router.get("/labs")
async def list_labs(eveng: EVENGClient = Depends(get_eveng)) -> dict:
    try:
        labs = await eveng.list_labs()
        return {"labs": labs}
    except EVENGError as e:
        raise HTTPException(status_code=502, detail=f"EVE-NG error: {e}")


@router.get("/vendors")
async def list_vendors() -> dict:
    from eveng_compiler.models.vendor import VendorPlatform
    return {
        "vendors": [
            {"id": v.value, "name": v.display_name, "supports_eigrp": v.supports_eigrp}
            for v in VendorPlatform
        ]
    }


@router.get("/protocols")
async def list_protocols() -> dict:
    from eveng_compiler.protocols.registry import get_protocol_registry
    registry = get_protocol_registry()
    return {"protocols": [p.value for p in registry.list_protocols()]}
