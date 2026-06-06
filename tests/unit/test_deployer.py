"""Test deployment engine."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from eveng_compiler.deployer.deployer import Deployer
from eveng_compiler.models.deployment import DeploymentStatus
from eveng_compiler.models.topology import Topology


class TestDeployer:
    @pytest.mark.asyncio
    async def test_dry_run(self, mock_eveng, sample_topology):
        deployer = Deployer(eveng=mock_eveng, startup_wait=0, convergence_wait=0)
        result = await deployer.deploy(sample_topology, dry_run=True)

        assert result.success
        assert result.status == DeploymentStatus.COMPLETED
        mock_eveng.create_lab.assert_not_called()

    @pytest.mark.asyncio
    async def test_deploy_creates_lab(self, mock_eveng, sample_topology):
        deployer = Deployer(eveng=mock_eveng, startup_wait=0, convergence_wait=0)
        result = await deployer.deploy(sample_topology)

        assert result.success
        mock_eveng.create_lab.assert_called_once()

    @pytest.mark.asyncio
    async def test_deploy_creates_nodes(self, mock_eveng, sample_topology):
        deployer = Deployer(eveng=mock_eveng, startup_wait=0, convergence_wait=0)
        result = await deployer.deploy(sample_topology)

        assert mock_eveng.create_node.call_count == 2  # R1, R2

    @pytest.mark.asyncio
    async def test_deploy_pushes_configs(self, mock_eveng, sample_topology):
        for node in sample_topology.nodes:
            node.startup_config = f"hostname {node.name}"

        deployer = Deployer(eveng=mock_eveng, startup_wait=0, convergence_wait=0)
        result = await deployer.deploy(sample_topology)

        assert result.configs_pushed > 0

    @pytest.mark.asyncio
    async def test_deploy_failure_handled(self, mock_eveng, sample_topology):
        mock_eveng.create_lab.side_effect = Exception("Connection refused")

        deployer = Deployer(eveng=mock_eveng, startup_wait=0, convergence_wait=0)
        result = await deployer.deploy(sample_topology)

        assert not result.success
        assert result.status == DeploymentStatus.FAILED
        assert len(result.errors) > 0
