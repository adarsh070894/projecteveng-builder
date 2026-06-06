"""Rollback manager — reverses deployment operations."""

from __future__ import annotations

import logging
from typing import Any

from eveng_compiler.eveng.client import EVENGClient
from eveng_compiler.models.deployment import (
    DeploymentState,
    DeploymentStatus,
    RollbackCheckpoint,
)

logger = logging.getLogger(__name__)


class RollbackManager:
    """Rolls back deployment operations in reverse order."""

    def __init__(self, eveng: EVENGClient) -> None:
        self._eveng = eveng

    async def rollback(
        self,
        state: DeploymentState,
        to_checkpoint: str | None = None,
    ) -> bool:
        logger.info("Rolling back deployment %s", state.deployment_id)
        state.status = DeploymentStatus.ROLLING_BACK

        checkpoints = list(reversed(state.checkpoints))
        if to_checkpoint:
            idx = next(
                (i for i, cp in enumerate(checkpoints) if cp.checkpoint_id == to_checkpoint),
                None,
            )
            if idx is not None:
                checkpoints = checkpoints[:idx + 1]

        success = True
        for checkpoint in checkpoints:
            try:
                await self._rollback_checkpoint(checkpoint, state)
            except Exception as e:
                logger.error("Rollback failed at checkpoint %s: %s", checkpoint.checkpoint_id, e)
                state.add_error(f"Rollback failed at {checkpoint.checkpoint_id}: {e}")
                success = False

        state.status = DeploymentStatus.ROLLED_BACK if success else DeploymentStatus.FAILED
        return success

    async def rollback_lab(self, lab_path: str) -> bool:
        try:
            logger.info("Deleting lab: %s", lab_path)
            await self._eveng.stop_all(lab_path)
            await self._eveng.delete_lab(lab_path)
            return True
        except Exception as e:
            logger.error("Failed to delete lab %s: %s", lab_path, e)
            return False

    async def _rollback_checkpoint(
        self, checkpoint: RollbackCheckpoint, state: DeploymentState
    ) -> None:
        lab_path = checkpoint.lab_id or state.lab_id
        if not lab_path:
            return

        state.add_log(f"Rolling back checkpoint: {checkpoint.description}")

        if checkpoint.stage == DeploymentStatus.CREATING_LAB:
            try:
                await self._eveng.stop_all(lab_path)
            except Exception:
                pass
            await self._eveng.delete_lab(lab_path)
            state.add_log(f"Deleted lab: {lab_path}")

        elif checkpoint.stage == DeploymentStatus.CREATING_NODES:
            for node_id in reversed(checkpoint.node_ids):
                try:
                    await self._eveng.stop_node(lab_path, node_id)
                    await self._eveng.delete_node(lab_path, node_id)
                    state.add_log(f"Deleted node {node_id}")
                except Exception as e:
                    logger.warning("Could not delete node %d: %s", node_id, e)

        elif checkpoint.stage == DeploymentStatus.PUSHING_CONFIGS:
            for node_name, prev_config in checkpoint.previous_configs.items():
                node_state = state.node_states.get(node_name)
                if node_state and node_state.eveng_node_id:
                    try:
                        if prev_config:
                            await self._eveng.set_startup_config(
                                lab_path, node_state.eveng_node_id, prev_config
                            )
                        state.add_log(f"Restored config for {node_name}")
                    except Exception as e:
                        logger.warning("Could not restore config for %s: %s", node_name, e)
