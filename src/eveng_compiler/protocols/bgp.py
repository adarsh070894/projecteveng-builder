"""BGP protocol module."""

from __future__ import annotations

from ipaddress import IPv4Network
from typing import Any, TYPE_CHECKING

from eveng_compiler.models.protocols import (
    BGPConfig,
    BGPNeighbor,
    ProtocolConfig,
    ProtocolType,
    RedistributionConfig,
)
from eveng_compiler.models.topology import Topology, TopologyIntent
from eveng_compiler.protocols.base import ProtocolModule, ValidationCheck

if TYPE_CHECKING:
    from eveng_compiler.ipam.engine import IPAMEngine


class BGPModule(ProtocolModule):
    @property
    def protocol_type(self) -> ProtocolType:
        return ProtocolType.BGP

    def compile(
        self,
        intent: TopologyIntent,
        topology: Topology,
        ipam: IPAMEngine,
    ) -> dict[str, ProtocolConfig]:
        bgp_intents = [p for p in intent.protocols if p.protocol.lower() == "bgp"]
        if not bgp_intents:
            return {}

        configs: dict[str, ProtocolConfig] = {}
        redistribution_nodes = {
            r.node for r in intent.redistributions if r.into_protocol.lower() == "bgp"
        }

        as_assignments = self._resolve_as_assignments(bgp_intents, topology)

        for node_name, local_as in as_assignments.items():
            node = topology.get_node(node_name)
            if not node:
                continue

            neighbors: list[BGPNeighbor] = []
            links = topology.get_links_for_node(node_name)

            for link in links:
                peer_name, peer_iface_name = topology.get_peer_interface(node_name, link)
                if peer_name not in as_assignments:
                    continue

                peer = topology.get_node(peer_name)
                if not peer:
                    continue

                peer_iface = peer.get_interface(peer_iface_name)
                if not peer_iface or not peer_iface.ip_address:
                    continue

                remote_as = as_assignments[peer_name]
                is_ibgp = local_as == remote_as

                neighbor = BGPNeighbor(
                    address=peer_iface.ip_address.ip,
                    remote_as=remote_as,
                    update_source="Loopback0" if is_ibgp and node.loopback else None,
                    next_hop_self=is_ibgp,
                    description=f"To {peer_name}",
                )

                if is_ibgp and node.loopback and peer.loopback:
                    neighbor.address = peer.loopback.ip

                neighbors.append(neighbor)

            networks: list[IPv4Network] = []
            if node.loopback:
                networks.append(IPv4Network(f"{node.loopback.ip}/32"))

            redistributions: list[RedistributionConfig] = []
            if node_name in redistribution_nodes:
                for r in intent.redistributions:
                    if r.node == node_name and r.into_protocol.lower() == "bgp":
                        from_proto = ProtocolType(r.from_protocol.lower())
                        redistributions.append(RedistributionConfig(
                            from_protocol=from_proto,
                        ))

            bgp_config = BGPConfig(
                local_as=local_as,
                router_id=node.router_id or (node.loopback.ip if node.loopback else None),
                neighbors=neighbors,
                networks=networks,
                redistributions=redistributions,
            )

            if node_name in configs:
                configs[node_name].bgp = bgp_config
            else:
                configs[node_name] = ProtocolConfig(
                    node_name=node_name, bgp=bgp_config
                )

        return configs

    def _resolve_as_assignments(
        self, bgp_intents: list[Any], topology: Topology
    ) -> dict[str, int]:
        assignments: dict[str, int] = {}
        base_as = 65001

        for pi in bgp_intents:
            as_number = pi.parameters.get("as_number")
            as_map = pi.parameters.get("as_map", {})
            target_nodes = pi.nodes or [n.name for n in topology.nodes]

            if as_map:
                for node_name, asn in as_map.items():
                    assignments[node_name] = int(asn)
            elif as_number:
                for node_name in target_nodes:
                    assignments[node_name] = int(as_number)
            else:
                for i, node_name in enumerate(target_nodes):
                    assignments[node_name] = base_as + i

        return assignments

    def validate_intent(self, intent: TopologyIntent, topology: Topology) -> list[str]:
        errors = []
        bgp_intents = [p for p in intent.protocols if p.protocol.lower() == "bgp"]

        for pi in bgp_intents:
            target_nodes = pi.nodes or [n.name for n in topology.nodes]
            for node_name in target_nodes:
                if not topology.get_node(node_name):
                    errors.append(f"BGP references unknown node: {node_name}")

        return errors

    def get_validation_checks(self, topology: Topology) -> list[ValidationCheck]:
        checks: list[ValidationCheck] = []

        for node in topology.nodes:
            links = topology.get_links_for_node(node.name)
            bgp_peers_found = False

            for link in links:
                peer_name, _ = topology.get_peer_interface(node.name, link)
                peer = topology.get_node(peer_name)
                if peer:
                    checks.append(ValidationCheck(
                        name=f"bgp_neighbor_{node.name}_{peer_name}",
                        node=node.name,
                        protocol=ProtocolType.BGP,
                        command="show ip bgp summary",
                        expected="Established",
                        description=f"Verify BGP session between {node.name} and {peer_name}",
                    ))
                    bgp_peers_found = True

            if bgp_peers_found:
                checks.append(ValidationCheck(
                    name=f"bgp_routes_{node.name}",
                    node=node.name,
                    protocol=ProtocolType.BGP,
                    command="show ip bgp",
                    expected="*>",
                    description=f"Verify BGP routes on {node.name}",
                ))

        return checks
