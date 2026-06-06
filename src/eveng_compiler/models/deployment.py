"""Deployment state tracking and validation models."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DeploymentStatus(str, Enum):
    PENDING = "pending"
    PARSING = "parsing"
    COMPILING = "compiling"
    VALIDATING_SCHEMA = "validating_schema"
    CREATING_LAB = "creating_lab"
    CREATING_NODES = "creating_nodes"
    CREATING_LINKS = "creating_links"
    STARTING_NODES = "starting_nodes"
    PUSHING_CONFIGS = "pushing_configs"
    WAITING_CONVERGENCE = "waiting_convergence"
    VALIDATING_DEPLOYMENT = "validating_deployment"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLING_BACK = "rolling_back"
    ROLLED_BACK = "rolled_back"


class ValidationStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    SKIP = "skip"


class ValidationResult(BaseModel):
    """Result of a single validation check."""
    check_name: str
    status: ValidationStatus
    node: str
    details: str = ""
    expected: str = ""
    actual: str = ""
    evidence: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class NodeDeploymentState(BaseModel):
    """Deployment state for a single node."""
    node_name: str
    eveng_node_id: int | None = None
    status: DeploymentStatus = DeploymentStatus.PENDING
    config_pushed: bool = False
    config_verified: bool = False
    interfaces_up: bool = False
    protocols_converged: bool = False
    error: str | None = None
    validations: list[ValidationResult] = Field(default_factory=list)


class RollbackCheckpoint(BaseModel):
    """Snapshot for rollback capability."""
    checkpoint_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    lab_id: str | None = None
    node_ids: list[int] = Field(default_factory=list)
    network_ids: list[int] = Field(default_factory=list)
    previous_configs: dict[str, str] = Field(default_factory=dict)
    stage: DeploymentStatus = DeploymentStatus.PENDING
    description: str = ""


class DeploymentState(BaseModel):
    """Complete deployment state."""
    deployment_id: str
    status: DeploymentStatus = DeploymentStatus.PENDING
    lab_id: str | None = None
    lab_name: str = ""
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    node_states: dict[str, NodeDeploymentState] = Field(default_factory=dict)
    checkpoints: list[RollbackCheckpoint] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def add_log(self, message: str) -> None:
        entry = f"[{datetime.utcnow().isoformat()}] {message}"
        self.logs.append(entry)

    def add_error(self, message: str) -> None:
        self.errors.append(message)
        self.add_log(f"ERROR: {message}")

    @property
    def is_terminal(self) -> bool:
        return self.status in (
            DeploymentStatus.COMPLETED,
            DeploymentStatus.FAILED,
            DeploymentStatus.ROLLED_BACK,
        )


class DeploymentPlan(BaseModel):
    """Ordered sequence of deployment operations."""
    deployment_id: str
    steps: list[DeploymentStep] = Field(default_factory=list)
    estimated_duration_seconds: int = 0
    requires_confirmation: bool = False


class DeploymentStep(BaseModel):
    """Single step in a deployment plan."""
    order: int
    action: str
    target: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    rollback_action: str | None = None
    timeout_seconds: int = 60
    description: str = ""


class DeploymentResult(BaseModel):
    """Final result of a deployment."""
    deployment_id: str
    success: bool
    status: DeploymentStatus
    lab_id: str | None = None
    lab_url: str | None = None
    duration_seconds: float = 0
    nodes_deployed: int = 0
    links_created: int = 0
    configs_pushed: int = 0
    validations: list[ValidationResult] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    topology_diagram: str | None = None
    report_url: str | None = None

    @property
    def validation_pass_rate(self) -> float:
        if not self.validations:
            return 0.0
        passed = sum(1 for v in self.validations if v.status == ValidationStatus.PASS)
        return passed / len(self.validations)
