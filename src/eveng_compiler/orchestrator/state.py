"""LangGraph workflow state."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from eveng_compiler.models.deployment import DeploymentResult, DeploymentStatus, ValidationResult
from eveng_compiler.models.protocols import ProtocolConfig
from eveng_compiler.models.topology import Topology, TopologyIntent
from eveng_compiler.models.vendor import VendorPlatform


class WorkflowState(BaseModel):
    """State passed between LangGraph nodes."""

    # Input
    prompt: str = ""
    vendor: VendorPlatform = VendorPlatform.CISCO_IOS
    lab_name: str | None = None
    dry_run: bool = False
    auto_start: bool = True
    run_validation: bool = True

    # Pipeline stages
    status: DeploymentStatus = DeploymentStatus.PENDING
    intent: TopologyIntent | None = None
    topology: Topology | None = None
    protocol_configs: dict[str, Any] = Field(default_factory=dict)
    deployment_result: DeploymentResult | None = None
    validation_results: list[ValidationResult] = Field(default_factory=list)

    # Error tracking
    errors: list[str] = Field(default_factory=list)
    current_step: str = ""

    # Self-healing
    remediation_attempts: int = 0
    max_remediation_attempts: int = 3

    class Config:
        arbitrary_types_allowed = True
