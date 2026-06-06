"""Deployment engine — provisions topology to EVE-NG."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime
from typing import Any

from eveng_compiler.drivers.base import get_registry
from eveng_compiler.eveng.client import EVENGClient
from eveng_compiler.models.deployment import (
    DeploymentResult,
    DeploymentState,
    DeploymentStatus,
    NodeDeploymentState,
    RollbackCheckpoint,
    ValidationResult,
    ValidationStatus,
)
from eveng_compiler.models.topology import Topology

logger = logging.getLogger(__name__)


class Deployer:
    def __init__(
        self,
        eveng: EVENGClient,
        startup_wait: int = 60,
        convergence_wait: int = 30,
    ) -> None:
        self._eveng = eveng
        self._startup_wait = startup_wait
        self._convergence_wait = convergence_wait

    async def deploy(self, topology: Topology, dry_run: bool = False) -> DeploymentResult:
        deployment_id = str(uuid.uuid4())[:12]
        state = DeploymentState(
            deployment_id=deployment_id,
            lab_name=topology.metadata.name,
        )
        start_time = datetime.utcnow()

        try:
            if dry_run:
                state.add_log("Dry run mode — skipping EVE-NG operations")
                state.status = DeploymentStatus.COMPLETED
                return self._build_result(state, topology, start_time)

            await self._create_lab(topology, state)
            await self._create_nodes(topology, state)
            await self._create_links(topology, state)
            await self._push_configs(topology, state)
            await self._set_config_flag(topology, state)
            await self._wipe_and_start_nodes(topology, state)

            state.status = DeploymentStatus.WAITING_CONVERGENCE
            state.add_log(f"Waiting {self._convergence_wait}s for protocol convergence")
            await asyncio.sleep(self._convergence_wait)

            state.status = DeploymentStatus.COMPLETED
            state.add_log("Deployment completed successfully")

        except Exception as e:
            state.status = DeploymentStatus.FAILED
            state.add_error(f"Deployment failed: {e}")
            logger.exception("Deployment %s failed", deployment_id)
        finally:
            await self._eveng.disconnect()
            logger.info("Released EVE-NG session")

        return self._build_result(state, topology, start_time)

    async def _create_lab(self, topology: Topology, state: DeploymentState) -> None:
        state.status = DeploymentStatus.CREATING_LAB
        state.add_log(f"Creating lab: {topology.metadata.name}")

        lab_path = await self._eveng.create_lab(
            name=topology.metadata.name,
            description=topology.metadata.description,
            author=topology.metadata.author,
        )
        state.lab_id = lab_path
        topology.metadata.lab_id = lab_path

        state.checkpoints.append(RollbackCheckpoint(
            checkpoint_id=f"lab_{state.deployment_id}",
            lab_id=lab_path,
            stage=DeploymentStatus.CREATING_LAB,
            description="Lab created",
        ))

    async def _create_nodes(self, topology: Topology, state: DeploymentState) -> None:
        state.status = DeploymentStatus.CREATING_NODES
        lab_path = state.lab_id
        assert lab_path

        driver_registry = get_registry()

        for node in topology.nodes:
            state.add_log(f"Creating node: {node.name}")
            driver = driver_registry.get(node.vendor)
            eveng_config = driver.get_eveng_node_config()

            node_id = await self._eveng.create_node(
                lab_path=lab_path,
                name=node.name,
                node_type=eveng_config.get("type", "qemu"),
                template=eveng_config.get("template", ""),
                ram=eveng_config.get("ram", 1024),
                cpu=eveng_config.get("cpu", 1),
                ethernet=eveng_config.get("ethernet", 4),
                left=node.position[0],
                top=node.position[1],
                config="imported",
            )
            node.eveng_node_id = node_id

            state.node_states[node.name] = NodeDeploymentState(
                node_name=node.name,
                eveng_node_id=node_id,
                status=DeploymentStatus.CREATING_NODES,
            )

        checkpoint = state.checkpoints[-1] if state.checkpoints else RollbackCheckpoint(
            checkpoint_id=f"nodes_{state.deployment_id}",
            lab_id=lab_path,
            stage=DeploymentStatus.CREATING_NODES,
        )
        checkpoint.node_ids = [n.eveng_node_id for n in topology.nodes if n.eveng_node_id]
        if checkpoint not in state.checkpoints:
            state.checkpoints.append(checkpoint)

    async def _create_links(self, topology: Topology, state: DeploymentState) -> None:
        state.status = DeploymentStatus.CREATING_LINKS
        lab_path = state.lab_id
        assert lab_path

        for link in topology.links:
            src_node = topology.get_node(link.source_node)
            tgt_node = topology.get_node(link.target_node)
            if not src_node or not tgt_node:
                continue
            if src_node.eveng_node_id is None or tgt_node.eveng_node_id is None:
                continue

            src_iface = src_node.get_interface(link.source_interface)
            tgt_iface = tgt_node.get_interface(link.target_interface)
            if not src_iface or not tgt_iface:
                continue

            src_eveng_id = src_iface.eveng_interface_id or 0
            tgt_eveng_id = tgt_iface.eveng_interface_id or 0

            state.add_log(
                f"Creating link: {link.source_node}:{link.source_interface} <-> "
                f"{link.target_node}:{link.target_interface}"
            )

            net_id = await self._eveng.create_p2p_link(
                lab_path=lab_path,
                node1_id=src_node.eveng_node_id,
                node1_iface=src_eveng_id,
                node2_id=tgt_node.eveng_node_id,
                node2_iface=tgt_eveng_id,
            )
            link.eveng_network_id = net_id

    async def _hide_bridge_networks(self, topology: Topology, state: DeploymentState) -> None:
        """Hide p2p bridge networks so they don't clutter the topology view."""
        lab_path = state.lab_id
        assert lab_path

        state.add_log("Hiding bridge networks")
        for link in topology.links:
            if link.eveng_network_id:
                try:
                    await self._eveng.hide_network(lab_path, link.eveng_network_id)
                except Exception:
                    pass

    async def _add_topology_labels(self, topology: Topology, state: DeploymentState) -> None:
        """Add IP address labels and topology description as text objects."""
        lab_path = state.lab_id
        assert lab_path

        state.add_log("Adding topology labels")

        # Add title
        desc = topology.metadata.description or topology.metadata.name
        title_html = f"<h3>{topology.metadata.name}</h3><p>{desc}</p>"
        await self._eveng.add_text_object(
            lab_path, text=title_html, x=350, y=20, name="title",
        )

        # Add IP labels near each node
        for node in topology.nodes:
            lines = [f"<b>{node.name}</b>"]
            if node.loopback:
                lines.append(f"Lo0: {node.loopback.ip}")
            for iface in node.interfaces:
                if iface.ip_address:
                    lines.append(f"{iface.name}: {iface.ip_address}")
            label_html = "<br>".join(lines)

            await self._eveng.add_text_object(
                lab_path, text=label_html,
                x=node.position[0] - 30, y=node.position[1] + 60,
                name=f"{node.name}_info",
            )

        # Add link subnet labels at midpoint between nodes
        for link in topology.links:
            src = topology.get_node(link.source_node)
            tgt = topology.get_node(link.target_node)
            if src and tgt and link.subnet:
                mid_x = (src.position[0] + tgt.position[0]) // 2
                mid_y = (src.position[1] + tgt.position[1]) // 2
                await self._eveng.add_text_object(
                    lab_path, text=f"<i>{link.subnet}</i>",
                    x=mid_x, y=mid_y - 20,
                    name=f"link_{link.id[:8]}",
                )

    async def _push_configs(self, topology: Topology, state: DeploymentState) -> None:
        state.status = DeploymentStatus.PUSHING_CONFIGS
        lab_path = state.lab_id
        assert lab_path

        for node in topology.nodes:
            if not node.startup_config or node.eveng_node_id is None:
                continue

            state.add_log(f"Pushing startup config to {node.name}")
            await self._eveng.set_startup_config(
                lab_path=lab_path,
                node_id=node.eveng_node_id,
                config=node.startup_config,
            )

            node_state = state.node_states.get(node.name)
            if node_state:
                node_state.config_pushed = True
                node_state.status = DeploymentStatus.PUSHING_CONFIGS

    async def _set_config_flag(self, topology: Topology, state: DeploymentState) -> None:
        """Set config=1 on each node so EVE-NG applies startup-config on boot."""
        lab_path = state.lab_id
        assert lab_path

        for node in topology.nodes:
            if node.eveng_node_id is None:
                continue
            state.add_log(f"Setting config flag for {node.name}")
            await self._eveng.set_node_config_flag(lab_path, node.eveng_node_id)

    async def _wipe_and_start_nodes(self, topology: Topology, state: DeploymentState) -> None:
        """Wipe nodes (clear NVRAM) then start so startup-config is injected fresh."""
        state.status = DeploymentStatus.STARTING_NODES
        lab_path = state.lab_id
        assert lab_path

        for node in topology.nodes:
            if node.eveng_node_id is None:
                continue
            state.add_log(f"Wiping node {node.name}")
            await self._eveng.wipe_node(lab_path, node.eveng_node_id)

        state.add_log("Starting all nodes")
        for node in topology.nodes:
            if node.eveng_node_id is None:
                continue
            await self._eveng.start_node(lab_path, node.eveng_node_id)

        state.add_log(f"Waiting {self._startup_wait}s for nodes to boot")
        await asyncio.sleep(self._startup_wait)

        for node_state in state.node_states.values():
            node_state.status = DeploymentStatus.STARTING_NODES

    def _build_result(
        self,
        state: DeploymentState,
        topology: Topology,
        start_time: datetime,
    ) -> DeploymentResult:
        duration = (datetime.utcnow() - start_time).total_seconds()

        lab_url = None
        if state.lab_id:
            base = self._eveng._base_url.replace("/api", "")
            lab_url = f"{base}/#/lab/{state.lab_id}"

        return DeploymentResult(
            deployment_id=state.deployment_id,
            success=state.status == DeploymentStatus.COMPLETED,
            status=state.status,
            lab_id=state.lab_id,
            lab_url=lab_url,
            duration_seconds=duration,
            nodes_deployed=len([n for n in state.node_states.values() if n.eveng_node_id]),
            links_created=len(topology.links),
            configs_pushed=len([n for n in state.node_states.values() if n.config_pushed]),
            errors=state.errors,
        )
