"""EIGRP protocol module."""

from __future__ import annotations

from ipaddress import IPv4Network
from typing import Any, TYPE_CHECKING

from eveng_compiler.models.protocols import (
    EIGRPConfig,
    ProtocolConfig,
    ProtocolType,
    RedistributionConfig,
)
from eveng_compiler.models.topology import Topology, TopologyIntent
from eveng_compiler.protocols.base import ProtocolModule, ValidationCheck

if TYPE_CHECKING:
    from eveng_compiler.ipam.engine import IPAMEngine


class EIGRPModule(ProtocolModule):
    @property
    def protocol_type(self) -> ProtocolType:
        return ProtocolType.EIGRP

    def compile(
        self,
        intent: TopologyIntent,
        topology: Topology,
        ipam: IPAMEngine,
    ) -> dict[str, ProtocolConfig]:
        eigrp_intents = [p for p in intent.protocols if p.protocol.lower() == "eigrp"]
        if not eigrp_intents:
            return {}

        configs: dict[str, ProtocolConfig] = {}
        redistribution_nodes = {
            r.node for r in intent.redistributions if r.into_protocol.lower() == "eigrp"
        }

        for pi in eigrp_intents:
            as_number = pi.parameters.get("as_number", 100)
            target_nodes = pi.nodes or [n.name for n in topology.nodes]

            for node_name in target_nodes:
                node = topology.get_node(node_name)
                if not node:
                    continue

                if not node.vendor.supports_eigrp:
                    continue

                networks: list[IPv4Network] = []
                for iface in node.interfaces:
                    if iface.eigrp_as == as_number and iface.ip_address:
                        networks.append(iface.ip_address.network)
                    elif iface.eigrp_as is None and iface.ip_address:
                        should_include = any(
                            link for link in topology.get_links_for_node(node_name)
                            if (link.source_interface == iface.name or link.target_interface == iface.name)
                            and self._link_peer_in_eigrp(link, node_name, target_nodes)
                        )
                        if should_include:
                            iface.eigrp_as = as_number
                            networks.append(iface.ip_address.network)

                if node.loopback:
                    networks.append(IPv4Network(f"{node.loopback.ip}/32"))

                redistributions: list[RedistributionConfig] = []
                if node_name in redistribution_nodes:
                    for r in intent.redistributions:
                        if r.node == node_name and r.into_protocol.lower() == "eigrp":
                            from_proto = ProtocolType(r.from_protocol.lower())
                            metric_str = r.metric or "1000 100 255 1 1500"
                            redistributions.append(RedistributionConfig(
                                from_protocol=from_proto,
                                metric=metric_str,
                            ))

                eigrp_config = EIGRPConfig(
                    as_number=as_number,
                    router_id=node.router_id or (node.loopback.ip if node.loopback else None),
                    networks=networks,
                    redistributions=redistributions,
                )

                if node_name in configs:
                    configs[node_name].eigrp = eigrp_config
                else:
                    configs[node_name] = ProtocolConfig(
                        node_name=node_name, eigrp=eigrp_config
                    )

        return configs

    def _link_peer_in_eigrp(
        self, link: Any, node_name: str, eigrp_nodes: list[str]
    ) -> bool:
        peer = link.target_node if link.source_node == node_name else link.source_node
        return peer in eigrp_nodes

    def validate_intent(self, intent: TopologyIntent, topology: Topology) -> list[str]:
        errors = []
        eigrp_intents = [p for p in intent.protocols if p.protocol.lower() == "eigrp"]

        for pi in eigrp_intents:
            if "as_number" not in pi.parameters:
                errors.append("EIGRP intent missing AS number; defaulting to 100")

            target_nodes = pi.nodes or [n.name for n in topology.nodes]
            for node_name in target_nodes:
                node = topology.get_node(node_name)
                if not node:
                    errors.append(f"EIGRP references unknown node: {node_name}")
                elif not node.vendor.supports_eigrp:
                    errors.append(
                        f"EIGRP not supported on {node_name} ({node.vendor.display_name})"
                    )

        return errors

    def get_validation_checks(self, topology: Topology) -> list[ValidationCheck]:
        checks: list[ValidationCheck] = []

        eigrp_nodes = [
            n for n in topology.nodes
            if any(iface.eigrp_as is not None for iface in n.interfaces)
        ]

        for node in eigrp_nodes:
            links = topology.get_links_for_node(node.name)
            for link in links:
                peer_name, _ = topology.get_peer_interface(node.name, link)
                peer = topology.get_node(peer_name)
                if peer and any(i.eigrp_as is not None for i in peer.interfaces):
                    checks.append(ValidationCheck(
                        name=f"eigrp_neighbor_{node.name}_{peer_name}",
                        node=node.name,
                        protocol=ProtocolType.EIGRP,
                        command="show ip eigrp neighbors",
                        expected=peer_name,
                        description=f"Verify EIGRP adjacency between {node.name} and {peer_name}",
                    ))

            checks.append(ValidationCheck(
                name=f"eigrp_routes_{node.name}",
                node=node.name,
                protocol=ProtocolType.EIGRP,
                command="show ip route eigrp",
                expected="D",
                description=f"Verify EIGRP routes present on {node.name}",
            ))

        return checks
