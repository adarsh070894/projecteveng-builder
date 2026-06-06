"""Juniper JunOS vendor driver."""

from __future__ import annotations

import re
from typing import Any

from eveng_compiler.drivers.base import VendorDriver
from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


class JuniperJunOSDriver(VendorDriver):
    @property
    def vendor(self) -> VendorPlatform:
        return VendorPlatform.JUNIPER_JUNOS

    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        return f"ge-0/0/{port_number}"

    def get_loopback_name(self) -> str:
        return "lo0"

    def get_eveng_node_config(self) -> dict[str, Any]:
        return {"type": "qemu", "template": "vmx", "ram": 4096, "cpu": 2, "ethernet": 4, "icon": "Router.png"}

    def supports_protocol(self, protocol: ProtocolType) -> bool:
        return protocol != ProtocolType.EIGRP

    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        lines = [f"set system host-name {node.name}", "set system root-authentication encrypted-password \"$1$dummy\""]
        if node.loopback:
            lines.append(f"set interfaces lo0 unit 0 family inet address {node.loopback}")
        for iface in node.interfaces:
            lines.append(self.render_interface_config(iface))
        lines.append(self.render_protocol_config(protocol_config))
        lines.append("")
        return "\n".join(lines)

    def render_interface_config(self, interface: Interface) -> str:
        lines = []
        if interface.ip_address:
            lines.append(f"set interfaces {interface.name} unit 0 family inet address {interface.ip_address}")
        if interface.description:
            lines.append(f"set interfaces {interface.name} description \"{interface.description}\"")
        if not interface.enabled:
            lines.append(f"set interfaces {interface.name} disable")
        return "\n".join(lines)

    def render_protocol_config(self, protocol_config: ProtocolConfig) -> str:
        lines = []
        if protocol_config.ospf:
            ospf = protocol_config.ospf
            if ospf.router_id:
                lines.append(f"set routing-options router-id {ospf.router_id}")
            for area in ospf.areas:
                area_str = f"{area.area_id >> 24 & 0xFF}.{area.area_id >> 16 & 0xFF}.{area.area_id >> 8 & 0xFF}.{area.area_id & 0xFF}" if area.area_id > 0 else "0.0.0.0"
                if area.area_id == 0:
                    area_str = "0.0.0.0"
                else:
                    area_str = f"0.0.0.{area.area_id}"
                for iface_name in area.interfaces:
                    junos_iface = f"{iface_name}.0" if not iface_name.endswith(".0") and iface_name != "lo0" else iface_name
                    if iface_name == "lo0" or iface_name == "Loopback0":
                        junos_iface = "lo0.0"
                    lines.append(f"set protocols ospf area {area_str} interface {junos_iface}")
                if area.area_type == "stub":
                    lines.append(f"set protocols ospf area {area_str} stub")
                elif area.area_type == "nssa":
                    lines.append(f"set protocols ospf area {area_str} nssa")
            for redist in ospf.redistributions:
                lines.append(f"set policy-options policy-statement REDIST-{redist.from_protocol.value.upper()} from protocol {redist.from_protocol.value}")
                lines.append(f"set policy-options policy-statement REDIST-{redist.from_protocol.value.upper()} then accept")
                lines.append(f"set protocols ospf export REDIST-{redist.from_protocol.value.upper()}")

        if protocol_config.bgp:
            bgp = protocol_config.bgp
            lines.append(f"set routing-options autonomous-system {bgp.local_as}")
            if bgp.router_id:
                lines.append(f"set routing-options router-id {bgp.router_id}")
            for net in bgp.networks:
                lines.append(f"set routing-options rib inet.0 static route {net} discard")

            ibgp_neighbors = [n for n in bgp.neighbors if n.remote_as == bgp.local_as]
            ebgp_neighbors = [n for n in bgp.neighbors if n.remote_as != bgp.local_as]

            if ibgp_neighbors:
                lines.append("set protocols bgp group IBGP type internal")
                for n in ibgp_neighbors:
                    lines.append(f"set protocols bgp group IBGP neighbor {n.address}")
                    if n.update_source:
                        lines.append(f"set protocols bgp group IBGP local-address {n.address}")

            if ebgp_neighbors:
                for n in ebgp_neighbors:
                    group = f"EBGP-{n.remote_as}"
                    lines.append(f"set protocols bgp group {group} type external")
                    lines.append(f"set protocols bgp group {group} peer-as {n.remote_as}")
                    lines.append(f"set protocols bgp group {group} neighbor {n.address}")

            for redist in bgp.redistributions:
                lines.append(f"set policy-options policy-statement BGP-EXPORT from protocol {redist.from_protocol.value}")
                lines.append("set policy-options policy-statement BGP-EXPORT then accept")

        if protocol_config.static:
            for route in protocol_config.static.routes:
                nh = route.next_hop or "discard"
                lines.append(f"set routing-options static route {route.destination} next-hop {nh}")

        return "\n".join(lines)

    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        cmds = {
            ProtocolType.OSPF: ["show ospf neighbor", "show ospf database", "show route protocol ospf"],
            ProtocolType.BGP: ["show bgp summary", "show bgp", "show route protocol bgp"],
            ProtocolType.STATIC: ["show route protocol static"],
        }
        return cmds.get(protocol, [])

    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        neighbors = []
        if protocol == ProtocolType.OSPF:
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+(\S+)\s+(\w+)\s+", output):
                neighbors.append({"router_id": m.group(1), "interface": m.group(2), "state": m.group(3)})
        elif protocol == ProtocolType.BGP:
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+(\d+)\s+", output):
                neighbors.append({"address": m.group(1), "remote_as": m.group(2)})
        return neighbors

    def parse_routes(self, output: str) -> list[dict[str, str]]:
        routes = []
        for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+/\d+)\s+.*?>\s+to\s+(\d+\.\d+\.\d+\.\d+)", output):
            routes.append({"network": m.group(1), "next_hop": m.group(2)})
        return routes
