"""API request/response models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from eveng_compiler.models.deployment import (
    DeploymentStatus,
    ValidationResult,
    ValidationStatus,
)
from eveng_compiler.models.vendor import VendorPlatform


class TopologyRequest(BaseModel):
    """Natural language topology creation request."""
    prompt: str = Field(..., min_length=10, description="Natural language topology description")
    vendor: VendorPlatform = VendorPlatform.CISCO_IOS
    lab_name: str | None = None
    platform: str = Field(default="eveng", description="Deployment platform: eveng or cml")
    dry_run: bool = False
    auto_start: bool = True
    run_validation: bool = Field(default=True, alias="validate")
    tags: list[str] = Field(default_factory=list)


class TopologyResponse(BaseModel):
    """Response after topology processing."""
    deployment_id: str
    status: DeploymentStatus
    message: str
    lab_id: str | None = None
    lab_url: str | None = None
    topology_schema: dict[str, Any] | None = None
    errors: list[str] = Field(default_factory=list)


class DeploymentStatusResponse(BaseModel):
    """Deployment status polling response."""
    deployment_id: str
    status: DeploymentStatus
    progress_percent: float = 0.0
    current_step: str = ""
    nodes_created: int = 0
    links_created: int = 0
    configs_pushed: int = 0
    validations_passed: int = 0
    validations_failed: int = 0
    errors: list[str] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ValidationReport(BaseModel):
    """Validation report for a deployment."""
    deployment_id: str
    overall_status: ValidationStatus
    total_checks: int = 0
    passed: int = 0
    failed: int = 0
    warnings: int = 0
    skipped: int = 0
    results: list[ValidationResult] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def pass_rate(self) -> float:
        if self.total_checks == 0:
            return 0.0
        return self.passed / self.total_checks


class LabListResponse(BaseModel):
    """List of labs."""
    labs: list[LabSummary] = Field(default_factory=list)


class LabSummary(BaseModel):
    """Summary of a single lab."""
    lab_id: str
    name: str
    node_count: int = 0
    link_count: int = 0
    status: str = ""
    created_at: datetime | None = None


class RollbackRequest(BaseModel):
    """Rollback a deployment."""
    deployment_id: str
    checkpoint_id: str | None = None
    force: bool = False


class HealthResponse(BaseModel):
    """API health check response."""
    status: str = "ok"
    version: str = ""
    eveng_connected: bool = False
    llm_available: bool = False
    database_connected: bool = False
    uptime_seconds: float = 0
