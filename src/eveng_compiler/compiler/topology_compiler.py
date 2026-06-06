"""Topology compiler — transforms TopologyIntent into a fully-resolved Topology.

This is the deterministic core of the system. It takes the LLM-produced intent
and resolves addressing, interface names, protocol configs, and produces a
complete Topology ready for deployment.
"""

from __future__ import annotations

import logging
from typing import Any

from eveng_compiler.drivers.base import get_registry
from eveng_compiler.ipam.engine import IPAMEngine
from eveng_compiler.models.protocols import ProtocolConfig
from eveng_compiler.models.topology import (
    Interface,
    Link,
    LinkType,
    Node,
    Topology,
    TopologyIntent,
    TopologyMetadata,
)
from eveng_compiler.protocols.registry import get_protocol_registry

logger = logging.getLogger(__name__)


class TopologyCompiler:
    """Compiles TopologyIntent → Topology.

    The compiler is deterministic: same intent + same IPAM state = same output.
    """

    def __init__(self, ipam: IPAMEngine | None = None) -> None:
        self._ipam = ipam or IPAMEngine()
        self._driver_registry = get_registry()
        self._protocol_registry = get_protocol_registry()

    def compile(self, intent: TopologyIntent) -> Topology:
        logger.info("Compiling topology from intent: %s", intent.description)

        errors = self._validate_intent(intent)
        if errors:
            raise ValueError(f"Intent validation failed: {'; '.join(errors)}")

        topology = Topology(
            metadata=TopologyMetadata(
                name=self._derive_lab_name(intent),
                description=intent.description,
            ),
        )

        self._create_nodes(intent, topology)
        self._create_links(intent, topology)
        self._assign_addressing(topology)
        self._compile_protocols(intent, topology)
        self._generate_configs(topology)
        self._assign_positions(topology)

        logger.info(
            "Compiled topology: %d nodes, %d links",
            len(topology.nodes),
            len(topology.links),
        )
        return topology

    def _validate_intent(self, intent: TopologyIntent) -> list[str]:
        errors: list[str] = []

        if not intent.nodes:
            errors.append("No nodes defined in intent")

        node_names = {n.name for n in intent.nodes}
        for link in intent.links:
            if link.source not in node_names:
                errors.append(f"Link references unknown source node: {link.source}")
            if link.target not in node_names:
                errors.append(f"Link references unknown target node: {link.target}")

        for redist in intent.redistributions:
            if redist.node not in node_names:
                errors.append(f"Redistribution references unknown node: {redist.node}")

        return errors

    def _create_nodes(self, intent: TopologyIntent, topology: Topology) -> None:
        for ni in intent.nodes:
            driver = self._driver_registry.get(ni.vendor)
            loopback = self._ipam.allocate_loopback(ni.name)

            node = Node(
                name=ni.name,
                role=ni.role,
                vendor=ni.vendor,
                loopback=loopback,
                router_id=loopback.ip,
                image=driver.get_eveng_node_config().get("template", ""),
                ram=driver.get_eveng_node_config().get("ram", 1024),
                cpu=driver.get_eveng_node_config().get("cpu", 1),
            )
            topology.nodes.append(node)
            logger.debug("Created node %s (vendor=%s, lo=%s)", ni.name, ni.vendor.value, loopback)

    def _create_links(self, intent: TopologyIntent, topology: Topology) -> None:
        port_counters: dict[str, int] = {}

        for li in intent.links:
            src_node = topology.get_node(li.source)
            tgt_node = topology.get_node(li.target)
            if not src_node or not tgt_node:
                continue

            src_driver = self._driver_registry.get(src_node.vendor)
            tgt_driver = self._driver_registry.get(tgt_node.vendor)

            src_port = port_counters.get(li.source, 0)
            tgt_port = port_counters.get(li.target, 0)
            port_counters[li.source] = src_port + 1
            port_counters[li.target] = tgt_port + 1

            src_iface_name = src_driver.get_interface_name(src_port)
            tgt_iface_name = tgt_driver.get_interface_name(tgt_port)

            link = Link(
                source_node=li.source,
                source_interface=src_iface_name,
                target_node=li.target,
                target_interface=tgt_iface_name,
                link_type=li.link_type,
                description=f"{li.source} <-> {li.target}",
            )

            src_iface = Interface(
                name=src_iface_name,
                description=f"To {li.target}",
                link_id=link.id,
                eveng_interface_id=src_port,
            )
            tgt_iface = Interface(
                name=tgt_iface_name,
                description=f"To {li.source}",
                link_id=link.id,
                eveng_interface_id=tgt_port,
            )

            src_node.interfaces.append(src_iface)
            tgt_node.interfaces.append(tgt_iface)
            topology.links.append(link)

            logger.debug(
                "Created link %s:%s <-> %s:%s",
                li.source, src_iface_name, li.target, tgt_iface_name,
            )

    def _assign_addressing(self, topology: Topology) -> None:
        for link in topology.links:
            if link.link_type == LinkType.P2P:
                addr1, addr2 = self._ipam.allocate_p2p_subnet(link.id)
                link.subnet = addr1.network

                src_node = topology.get_node(link.source_node)
                tgt_node = topology.get_node(link.target_node)

                if src_node:
                    iface = src_node.get_interface(link.source_interface)
                    if iface:
                        iface.ip_address = addr1

                if tgt_node:
                    iface = tgt_node.get_interface(link.target_interface)
                    if iface:
                        iface.ip_address = addr2

    def _compile_protocols(self, intent: TopologyIntent, topology: Topology) -> None:
        merged_configs: dict[str, ProtocolConfig] = {
            node.name: ProtocolConfig(node_name=node.name)
            for node in topology.nodes
        }

        for protocol_type in self._protocol_registry.list_protocols():
            module = self._protocol_registry.get(protocol_type)
            proto_configs = module.compile(intent, topology, self._ipam)

            for node_name, pc in proto_configs.items():
                existing = merged_configs[node_name]
                if pc.ospf:
                    existing.ospf = pc.ospf
                if pc.eigrp:
                    existing.eigrp = pc.eigrp
                if pc.bgp and not existing.extra.get("evpn"):
                    existing.bgp = pc.bgp
                if pc.static:
                    existing.static = pc.static
                if pc.extra:
                    existing.extra.update(pc.extra)

        self._protocol_configs = merged_configs

    def _generate_configs(self, topology: Topology) -> None:
        for node in topology.nodes:
            driver = self._driver_registry.get(node.vendor)
            protocol_config = self._protocol_configs.get(
                node.name, ProtocolConfig(node_name=node.name)
            )
            config = driver.render_config(node, protocol_config, topology)
            node.config = config
            node.startup_config = config

    def _assign_positions(self, topology: Topology) -> None:
        import math
        n = len(topology.nodes)
        if n == 0:
            return

        center_x, center_y = 600, 400
        radius = max(200, n * 60)

        if n <= 2:
            for i, node in enumerate(topology.nodes):
                node.position = (center_x - 200 + i * 400, center_y)
        else:
            for i, node in enumerate(topology.nodes):
                angle = (2 * math.pi * i / n) - math.pi / 2
                x = int(center_x + radius * math.cos(angle))
                y = int(center_y + radius * math.sin(angle))
                node.position = (x, y)

    def _derive_lab_name(self, intent: TopologyIntent) -> str:
        import time
        ts = int(time.time()) % 100000
        protocols = {p.protocol.upper() for p in intent.protocols}
        if protocols:
            return f"{'_'.join(sorted(protocols))}_{len(intent.nodes)}n_{ts}"
        return f"topology_{len(intent.nodes)}n_{ts}"

    @property
    def protocol_configs(self) -> dict[str, ProtocolConfig]:
        return getattr(self, "_protocol_configs", {})
