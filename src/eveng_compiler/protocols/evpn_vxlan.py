"""EVPN/VXLAN protocol module for leaf-spine fabrics."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Network
from typing import Any, TYPE_CHECKING

from eveng_compiler.models.protocols import (
    BGPConfig,
    BGPNeighbor,
    ProtocolConfig,
    ProtocolType,
)
from eveng_compiler.models.topology import ProtocolIntent, Topology, TopologyIntent
from eveng_compiler.protocols.base import ProtocolModule, ValidationCheck

if TYPE_CHECKING:
    from eveng_compiler.ipam.engine import IPAMEngine


class EVPNVXLANModule(ProtocolModule):
    @property
    def protocol_type(self) -> ProtocolType:
        return ProtocolType.EVPN

    def compile(
        self,
        intent: TopologyIntent,
        topology: Topology,
        ipam: IPAMEngine,
    ) -> dict[str, ProtocolConfig]:
        evpn_intents = [
            p for p in intent.protocols
            if p.protocol.lower() in ("evpn", "vxlan", "evpn-vxlan", "vxlan-evpn")
        ]
        desc_lower = intent.description.lower()
        has_evpn_keywords = any(kw in desc_lower for kw in ("evpn", "vxlan", "vtep", "vni", "leaf-spine", "leaf spine"))
        if not evpn_intents and not has_evpn_keywords:
            return {}
        if not evpn_intents and has_evpn_keywords:
            evpn_intents = [ProtocolIntent(protocol="evpn", nodes=[], parameters={})]

        configs: dict[str, ProtocolConfig] = {}
        spines, leafs = self._classify_nodes(intent, topology)
        base_as = 65000
        vni_base = 10000
        vlan_base = 100

        spine_as = base_as
        for pi in evpn_intents:
            if pi.parameters.get("spine_as"):
                spine_as = int(pi.parameters["spine_as"])

        for i, node_name in enumerate(spines):
            node = topology.get_node(node_name)
            if not node:
                continue

            neighbors = []
            for leaf_name in leafs:
                leaf = topology.get_node(leaf_name)
                if not leaf:
                    continue
                leaf_iface = self._find_interface_to(topology, node_name, leaf_name)
                if leaf_iface:
                    leaf_as = base_as + 1 + leafs.index(leaf_name)
                    neighbors.append(BGPNeighbor(
                        address=leaf_iface,
                        remote_as=leaf_as,
                        description=f"To {leaf_name}",
                        address_families=["ipv4_unicast", "evpn"],
                    ))

            bgp = BGPConfig(
                local_as=spine_as,
                router_id=node.router_id,
                neighbors=neighbors,
                networks=[IPv4Network(f"{node.loopback.ip}/32")] if node.loopback else [],
            )

            pc = ProtocolConfig(node_name=node_name, bgp=bgp)
            pc.extra["role"] = "spine"
            pc.extra["evpn"] = True
            configs[node_name] = pc

        for i, node_name in enumerate(leafs):
            node = topology.get_node(node_name)
            if not node:
                continue

            leaf_as = base_as + 1 + i
            neighbors = []

            for spine_name in spines:
                spine = topology.get_node(spine_name)
                if not spine:
                    continue
                spine_iface = self._find_interface_to(topology, node_name, spine_name)
                if spine_iface:
                    neighbors.append(BGPNeighbor(
                        address=spine_iface,
                        remote_as=spine_as,
                        description=f"To {spine_name}",
                        address_families=["ipv4_unicast", "evpn"],
                    ))

            bgp = BGPConfig(
                local_as=leaf_as,
                router_id=node.router_id,
                neighbors=neighbors,
                networks=[IPv4Network(f"{node.loopback.ip}/32")] if node.loopback else [],
            )

            pc = ProtocolConfig(node_name=node_name, bgp=bgp)
            pc.extra["role"] = "leaf"
            pc.extra["evpn"] = True
            pc.extra["vtep_source"] = str(node.loopback.ip) if node.loopback else ""
            pc.extra["vni"] = vni_base + i
            pc.extra["vlan"] = vlan_base + i
            pc.extra["leaf_as"] = leaf_as
            configs[node_name] = pc

        return configs

    def _classify_nodes(
        self, intent: TopologyIntent, topology: Topology
    ) -> tuple[list[str], list[str]]:
        spines = []
        leafs = []

        for pi in intent.protocols:
            if pi.protocol.lower() in ("evpn", "vxlan", "evpn-vxlan", "vxlan-evpn"):
                spine_names = pi.parameters.get("spines", [])
                leaf_names = pi.parameters.get("leafs", [])
                if spine_names:
                    spines = spine_names
                if leaf_names:
                    leafs = leaf_names

        if not spines and not leafs:
            for ni in intent.nodes:
                name_lower = ni.name.lower()
                if "spine" in name_lower or ni.role.value == "p":
                    spines.append(ni.name)
                elif "leaf" in name_lower or ni.role.value == "ce":
                    leafs.append(ni.name)

        if not spines and not leafs:
            all_nodes = [ni.name for ni in intent.nodes]
            link_count = {}
            for li in intent.links:
                link_count[li.source] = link_count.get(li.source, 0) + 1
                link_count[li.target] = link_count.get(li.target, 0) + 1
            sorted_nodes = sorted(all_nodes, key=lambda n: link_count.get(n, 0), reverse=True)
            spine_count = max(1, len(all_nodes) // 3)
            spines = sorted_nodes[:spine_count]
            leafs = sorted_nodes[spine_count:]

        return spines, leafs

    def _find_interface_to(
        self, topology: Topology, from_node: str, to_node: str
    ) -> IPv4Address | None:
        for link in topology.links:
            if link.source_node == from_node and link.target_node == to_node:
                peer = topology.get_node(to_node)
                if peer:
                    iface = peer.get_interface(link.target_interface)
                    if iface and iface.ip_address:
                        return iface.ip_address.ip
            elif link.target_node == from_node and link.source_node == to_node:
                peer = topology.get_node(to_node)
                if peer:
                    iface = peer.get_interface(link.source_interface)
                    if iface and iface.ip_address:
                        return iface.ip_address.ip
        return None

    def validate_intent(self, intent: TopologyIntent, topology: Topology) -> list[str]:
        errors = []
        evpn_intents = [
            p for p in intent.protocols
            if p.protocol.lower() in ("evpn", "vxlan", "evpn-vxlan", "vxlan-evpn")
        ]
        if not evpn_intents:
            return errors
        if len(intent.nodes) < 3:
            errors.append("EVPN fabric needs at least 3 nodes (1 spine + 2 leafs)")
        return errors

    def get_validation_checks(self, topology: Topology) -> list[ValidationCheck]:
        checks = []
        for node in topology.nodes:
            checks.append(ValidationCheck(
                name=f"bgp_evpn_{node.name}",
                node=node.name,
                protocol=ProtocolType.BGP,
                command="show bgp evpn summary",
                expected="Estab",
                description=f"Verify BGP EVPN sessions on {node.name}",
            ))
        return checks
