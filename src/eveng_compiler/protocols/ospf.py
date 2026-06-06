"""OSPF protocol module."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Network
from typing import Any, TYPE_CHECKING

from eveng_compiler.models.protocols import (
    OSPFArea,
    OSPFConfig,
    ProtocolConfig,
    ProtocolType,
    RedistributionConfig,
)
from eveng_compiler.models.topology import Topology, TopologyIntent
from eveng_compiler.protocols.base import ProtocolModule, ValidationCheck

if TYPE_CHECKING:
    from eveng_compiler.ipam.engine import IPAMEngine


class OSPFModule(ProtocolModule):
    @property
    def protocol_type(self) -> ProtocolType:
        return ProtocolType.OSPF

    def compile(
        self,
        intent: TopologyIntent,
        topology: Topology,
        ipam: IPAMEngine,
    ) -> dict[str, ProtocolConfig]:
        ospf_intents = [p for p in intent.protocols if p.protocol.lower() == "ospf"]
        if not ospf_intents:
            return {}

        configs: dict[str, ProtocolConfig] = {}
        area_assignments = self._resolve_areas(ospf_intents, topology)
        redistribution_nodes = {r.node for r in intent.redistributions if r.into_protocol.lower() == "ospf"}

        for node in topology.nodes:
            node_areas = area_assignments.get(node.name)
            if node_areas is None:
                continue

            areas: list[OSPFArea] = []
            for area_id in node_areas:
                area_interfaces = [
                    iface.name for iface in node.interfaces
                    if iface.ospf_area == area_id
                ]
                area_networks: list[IPv4Network] = []
                for iface in node.interfaces:
                    if iface.ospf_area == area_id and iface.ip_address:
                        area_networks.append(iface.ip_address.network)

                if node.loopback and area_id == min(node_areas):
                    area_networks.append(IPv4Network(f"{node.loopback.ip}/32"))
                    area_interfaces.append("Loopback0")

                areas.append(OSPFArea(
                    area_id=area_id,
                    networks=area_networks,
                    interfaces=area_interfaces,
                ))

            redistributions: list[RedistributionConfig] = []
            if node.name in redistribution_nodes:
                for r in intent.redistributions:
                    if r.node == node.name and r.into_protocol.lower() == "ospf":
                        from_proto = ProtocolType(r.from_protocol.lower())
                        redistributions.append(RedistributionConfig(
                            from_protocol=from_proto,
                            subnets=True,
                            metric_type=r.metric and int(r.metric) or None,
                        ))

            ospf_config = OSPFConfig(
                process_id=1,
                router_id=node.router_id or (node.loopback.ip if node.loopback else None),
                areas=areas,
                redistributions=redistributions,
            )

            if node.name in configs:
                configs[node.name].ospf = ospf_config
            else:
                configs[node.name] = ProtocolConfig(node_name=node.name, ospf=ospf_config)

        return configs

    def _resolve_areas(
        self,
        ospf_intents: list[Any],
        topology: Topology,
    ) -> dict[str, list[int]]:
        """Map each node to its OSPF area(s)."""
        node_areas: dict[str, list[int]] = {}

        for pi in ospf_intents:
            params = pi.parameters
            area_id = params.get("area", 0)
            nodes = pi.nodes

            if not nodes:
                nodes = [n.name for n in topology.nodes]

            area_map = params.get("area_map", {})
            if area_map:
                for node_name, a_id in area_map.items():
                    node_areas.setdefault(node_name, []).append(int(a_id))
            else:
                for node_name in nodes:
                    node_areas.setdefault(node_name, []).append(int(area_id))

        for node_name, areas in node_areas.items():
            node = topology.get_node(node_name)
            if not node:
                continue
            for iface in node.interfaces:
                if iface.ospf_area is None and areas:
                    iface.ospf_area = areas[0]

        return node_areas

    def validate_intent(self, intent: TopologyIntent, topology: Topology) -> list[str]:
        errors = []
        ospf_intents = [p for p in intent.protocols if p.protocol.lower() == "ospf"]
        if not ospf_intents:
            return errors

        all_ospf_nodes = set()
        for pi in ospf_intents:
            if pi.nodes:
                all_ospf_nodes.update(pi.nodes)
            else:
                all_ospf_nodes.update(n.name for n in topology.nodes)

        for node_name in all_ospf_nodes:
            if not topology.get_node(node_name):
                errors.append(f"OSPF references unknown node: {node_name}")

        return errors

    def get_validation_checks(self, topology: Topology) -> list[ValidationCheck]:
        checks: list[ValidationCheck] = []

        ospf_nodes = [
            n for n in topology.nodes
            if any(iface.ospf_area is not None for iface in n.interfaces)
        ]

        for node in ospf_nodes:
            links = topology.get_links_for_node(node.name)
            for link in links:
                peer_name, _ = topology.get_peer_interface(node.name, link)
                peer = topology.get_node(peer_name)
                if peer and any(i.ospf_area is not None for i in peer.interfaces):
                    checks.append(ValidationCheck(
                        name=f"ospf_neighbor_{node.name}_{peer_name}",
                        node=node.name,
                        protocol=ProtocolType.OSPF,
                        command="show ip ospf neighbor",
                        expected=peer_name,
                        description=f"Verify OSPF adjacency between {node.name} and {peer_name}",
                    ))

            checks.append(ValidationCheck(
                name=f"ospf_routes_{node.name}",
                node=node.name,
                protocol=ProtocolType.OSPF,
                command="show ip route ospf",
                expected="O",
                description=f"Verify OSPF routes present on {node.name}",
            ))

        return checks
