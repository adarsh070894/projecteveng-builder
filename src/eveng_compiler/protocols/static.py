"""Static routing protocol module."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Network
from typing import Any, TYPE_CHECKING

from eveng_compiler.models.protocols import (
    ProtocolConfig,
    ProtocolType,
    StaticRoute,
    StaticRoutingConfig,
)
from eveng_compiler.models.topology import Topology, TopologyIntent
from eveng_compiler.protocols.base import ProtocolModule, ValidationCheck

if TYPE_CHECKING:
    from eveng_compiler.ipam.engine import IPAMEngine


class StaticModule(ProtocolModule):
    @property
    def protocol_type(self) -> ProtocolType:
        return ProtocolType.STATIC

    def compile(
        self,
        intent: TopologyIntent,
        topology: Topology,
        ipam: IPAMEngine,
    ) -> dict[str, ProtocolConfig]:
        static_intents = [p for p in intent.protocols if p.protocol.lower() == "static"]
        if not static_intents:
            return {}

        configs: dict[str, ProtocolConfig] = {}

        for pi in static_intents:
            target_nodes = pi.nodes or [n.name for n in topology.nodes]
            routes_spec = pi.parameters.get("routes", [])

            for node_name in target_nodes:
                node = topology.get_node(node_name)
                if not node:
                    continue

                routes: list[StaticRoute] = []

                for route_spec in routes_spec:
                    if isinstance(route_spec, dict):
                        dest = route_spec.get("destination", "0.0.0.0/0")
                        nh = route_spec.get("next_hop")
                        iface = route_spec.get("interface")
                        desc = route_spec.get("description", "")
                        routes.append(StaticRoute(
                            destination=IPv4Network(dest),
                            next_hop=IPv4Address(nh) if nh else None,
                            interface=iface,
                            description=desc,
                        ))

                if not routes and pi.parameters.get("default_route"):
                    links = topology.get_links_for_node(node_name)
                    if links:
                        link = links[0]
                        peer_name, peer_iface_name = topology.get_peer_interface(
                            node_name, link
                        )
                        peer = topology.get_node(peer_name)
                        if peer:
                            peer_iface = peer.get_interface(peer_iface_name)
                            if peer_iface and peer_iface.ip_address:
                                routes.append(StaticRoute(
                                    destination=IPv4Network("0.0.0.0/0"),
                                    next_hop=peer_iface.ip_address.ip,
                                    description="Default route",
                                ))

                if routes:
                    static_config = StaticRoutingConfig(routes=routes)
                    if node_name in configs:
                        configs[node_name].static = static_config
                    else:
                        configs[node_name] = ProtocolConfig(
                            node_name=node_name, static=static_config
                        )

        return configs

    def validate_intent(self, intent: TopologyIntent, topology: Topology) -> list[str]:
        errors = []
        static_intents = [p for p in intent.protocols if p.protocol.lower() == "static"]

        for pi in static_intents:
            target_nodes = pi.nodes or [n.name for n in topology.nodes]
            for node_name in target_nodes:
                if not topology.get_node(node_name):
                    errors.append(f"Static routing references unknown node: {node_name}")

        return errors

    def get_validation_checks(self, topology: Topology) -> list[ValidationCheck]:
        checks: list[ValidationCheck] = []

        for node in topology.nodes:
            checks.append(ValidationCheck(
                name=f"static_routes_{node.name}",
                node=node.name,
                protocol=ProtocolType.STATIC,
                command="show ip route static",
                expected="S",
                description=f"Verify static routes on {node.name}",
            ))

        return checks
