"""CML deployment engine — provisions topology via YAML import."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime
from typing import Any

import yaml

from eveng_compiler.cml.client import CMLClient
from eveng_compiler.models.deployment import (
    DeploymentResult,
    DeploymentState,
    DeploymentStatus,
    NodeDeploymentState,
    RollbackCheckpoint,
)
from eveng_compiler.models.topology import Topology
from eveng_compiler.models.vendor import VendorPlatform

logger = logging.getLogger(__name__)

VENDOR_TO_CML_NODE_DEF: dict[VendorPlatform, str] = {
    VendorPlatform.CISCO_IOS: "iosv",
    VendorPlatform.CISCO_IOSXE: "csr1000v",
    VendorPlatform.CISCO_IOSXR: "iosxrv9000",
    VendorPlatform.CISCO_NXOS: "nxosv9000",
    VendorPlatform.ARISTA_EOS: "iosv",
    VendorPlatform.FRROUTING: "frr",
    VendorPlatform.JUNIPER_JUNOS: "iosv",
    VendorPlatform.NOKIA_SROS: "iosv",
}


class CMLDeployer:
    def __init__(
        self,
        cml: CMLClient,
        startup_wait: int = 60,
        convergence_wait: int = 30,
    ) -> None:
        self._cml = cml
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
                state.add_log("Dry run mode — skipping CML operations")
                state.status = DeploymentStatus.COMPLETED
                return self._build_result(state, topology, start_time)

            topo_yaml = self._build_yaml(topology)
            state.add_log(f"Generated CML YAML topology ({len(topo_yaml)} bytes)")

            state.status = DeploymentStatus.CREATING_LAB
            lab_id = await self._cml.import_lab(topo_yaml)
            state.lab_id = lab_id
            topology.metadata.lab_id = lab_id
            state.add_log(f"Imported lab to CML: {lab_id}")

            for node in topology.nodes:
                state.node_states[node.name] = NodeDeploymentState(
                    node_name=node.name,
                    status=DeploymentStatus.CREATING_NODES,
                    config_pushed=True,
                )

            state.checkpoints.append(RollbackCheckpoint(
                checkpoint_id=f"lab_{state.deployment_id}",
                lab_id=lab_id,
                stage=DeploymentStatus.CREATING_LAB,
                description="Lab imported",
            ))

            state.status = DeploymentStatus.STARTING_NODES
            state.add_log("Starting CML lab")
            await self._cml.start_lab(lab_id)

            state.add_log(f"Waiting {self._startup_wait}s for nodes to boot")
            await asyncio.sleep(self._startup_wait)

            state.status = DeploymentStatus.COMPLETED
            state.add_log("Deployment completed successfully")

        except Exception as e:
            state.status = DeploymentStatus.FAILED
            state.add_error(f"Deployment failed: {e}")
            logger.exception("CML deployment %s failed", deployment_id)

        return self._build_result(state, topology, start_time)

    def _build_yaml(self, topology: Topology) -> str:
        iface_counter = 0
        node_iface_ids: dict[str, dict[int, str]] = {}

        yaml_nodes = []
        for node in topology.nodes:
            node_id = f"n{topology.nodes.index(node)}"
            node.metadata["cml_yaml_id"] = node_id
            node_def = VENDOR_TO_CML_NODE_DEF.get(node.vendor, "iosv")

            interfaces = []
            node_iface_ids[node.name] = {}
            # NX-OS 9000v: slot 0 = mgmt0, physical interfaces start at slot 1
            # IOSv/CSR: physical interfaces start at slot 0
            slot_offset = 1 if node_def == "nxosv9000" else 0
            for iface in node.interfaces:
                iface_id = f"i{iface_counter}"
                iface_counter += 1
                base_slot = iface.eveng_interface_id if iface.eveng_interface_id is not None else len(interfaces)
                slot = base_slot + slot_offset
                node_iface_ids[node.name][base_slot] = iface_id
                interfaces.append({
                    "id": iface_id,
                    "slot": slot,
                    "label": iface.name,
                    "type": "physical",
                })

            yaml_node: dict[str, Any] = {
                "id": node_id,
                "label": node.name,
                "node_definition": node_def,
                "x": node.position[0],
                "y": node.position[1],
                "interfaces": interfaces,
            }
            if node.startup_config:
                yaml_node["configuration"] = node.startup_config

            yaml_nodes.append(yaml_node)

        yaml_links = []
        for i, link in enumerate(topology.links):
            src_node = topology.get_node(link.source_node)
            tgt_node = topology.get_node(link.target_node)
            if not src_node or not tgt_node:
                continue

            src_iface = src_node.get_interface(link.source_interface)
            tgt_iface = tgt_node.get_interface(link.target_interface)
            if not src_iface or not tgt_iface:
                continue

            src_slot = src_iface.eveng_interface_id or 0
            tgt_slot = tgt_iface.eveng_interface_id or 0

            src_iface_id = node_iface_ids.get(link.source_node, {}).get(src_slot)
            tgt_iface_id = node_iface_ids.get(link.target_node, {}).get(tgt_slot)
            if not src_iface_id or not tgt_iface_id:
                continue

            yaml_links.append({
                "id": f"l{i}",
                "n1": src_node.metadata.get("cml_yaml_id", f"n{topology.nodes.index(src_node)}"),
                "i1": src_iface_id,
                "n2": tgt_node.metadata.get("cml_yaml_id", f"n{topology.nodes.index(tgt_node)}"),
                "i2": tgt_iface_id,
            })

        topo_dict = {
            "lab": {
                "title": topology.metadata.name,
                "description": topology.metadata.description,
                "version": "0.2.0",
            },
            "nodes": yaml_nodes,
            "links": yaml_links,
        }

        return yaml.dump(topo_dict, default_flow_style=False, sort_keys=False)

    def _build_result(
        self,
        state: DeploymentState,
        topology: Topology,
        start_time: datetime,
    ) -> DeploymentResult:
        duration = (datetime.utcnow() - start_time).total_seconds()

        lab_url = None
        if state.lab_id:
            base = self._cml._base_url.replace("/api/v0", "")
            lab_url = f"{base}/lab/{state.lab_id}"

        return DeploymentResult(
            deployment_id=state.deployment_id,
            success=state.status == DeploymentStatus.COMPLETED,
            status=state.status,
            lab_id=state.lab_id,
            lab_url=lab_url,
            duration_seconds=duration,
            nodes_deployed=len(topology.nodes),
            links_created=len(topology.links),
            configs_pushed=len([n for n in topology.nodes if n.startup_config]),
            errors=state.errors,
        )
