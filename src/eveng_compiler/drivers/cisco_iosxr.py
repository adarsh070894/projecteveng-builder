"""Cisco IOS-XR vendor driver."""

from __future__ import annotations

import re
from typing import Any

from eveng_compiler.drivers.base import VendorDriver
from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


class CiscoIOSXRDriver(VendorDriver):
    @property
    def vendor(self) -> VendorPlatform:
        return VendorPlatform.CISCO_IOSXR

    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        return f"GigabitEthernet0/0/0/{port_number}"

    def get_eveng_node_config(self) -> dict[str, Any]:
        return {"type": "qemu", "template": "xrv9k", "ram": 4096, "cpu": 2, "ethernet": 4, "icon": "Router.png"}

    def supports_protocol(self, protocol: ProtocolType) -> bool:
        return protocol != ProtocolType.EIGRP

    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        lines = [f"hostname {node.name}", "!"]
        if node.loopback:
            lines += [f"interface Loopback0", f" ipv4 address {node.loopback.ip} 255.255.255.255", " no shutdown", "!"]
        for iface in node.interfaces:
            lines.append(self.render_interface_config(iface))
        lines.append(self.render_protocol_config(protocol_config))
        lines += ["commit", "end", ""]
        return "\n".join(lines)

    def render_interface_config(self, interface: Interface) -> str:
        lines = [f"interface {interface.name}"]
        if interface.description:
            lines.append(f" description {interface.description}")
        if interface.ip_address:
            lines.append(f" ipv4 address {interface.ip_address.ip} {interface.ip_address.network.netmask}")
        lines.append(" no shutdown" if interface.enabled else " shutdown")
        lines.append("!")
        return "\n".join(lines)

    def render_protocol_config(self, protocol_config: ProtocolConfig) -> str:
        lines = []
        if protocol_config.ospf:
            ospf = protocol_config.ospf
            lines.append(f"router ospf {ospf.process_id}")
            if ospf.router_id:
                lines.append(f" router-id {ospf.router_id}")
            for area in ospf.areas:
                lines.append(f" area {area.area_id}")
                for iface_name in area.interfaces:
                    lines.append(f"  interface {iface_name}")
                    lines.append("   network point-to-point")
                    lines.append("  !")
                lines.append(" !")
            for redist in ospf.redistributions:
                lines.append(f" redistribute {redist.from_protocol.value}")
            lines.append("!")

        if protocol_config.bgp:
            bgp = protocol_config.bgp
            lines.append(f"router bgp {bgp.local_as}")
            if bgp.router_id:
                lines.append(f" bgp router-id {bgp.router_id}")
            lines.append(" address-family ipv4 unicast")
            for net in bgp.networks:
                lines.append(f"  network {net.network_address}/{net.prefixlen}")
            for redist in bgp.redistributions:
                lines.append(f"  redistribute {redist.from_protocol.value}")
            lines.append(" !")
            for neighbor in bgp.neighbors:
                lines.append(f" neighbor {neighbor.address}")
                lines.append(f"  remote-as {neighbor.remote_as}")
                if neighbor.update_source:
                    lines.append(f"  update-source {neighbor.update_source}")
                if neighbor.description:
                    lines.append(f"  description {neighbor.description}")
                lines.append("  address-family ipv4 unicast")
                if neighbor.next_hop_self:
                    lines.append("   next-hop-self")
                if neighbor.route_reflector_client:
                    lines.append("   route-reflector-client")
                lines.append("  !")
                lines.append(" !")
            lines.append("!")

        if protocol_config.static:
            lines.append("router static")
            lines.append(" address-family ipv4 unicast")
            for route in protocol_config.static.routes:
                r = f"  {route.destination.network_address}/{route.destination.prefixlen}"
                if route.next_hop:
                    r += f" {route.next_hop}"
                elif route.interface:
                    r += f" {route.interface}"
                lines.append(r)
            lines.append(" !")
            lines.append("!")

        return "\n".join(lines)

    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        cmds = {
            ProtocolType.OSPF: ["show ospf neighbor", "show ospf database", "show route ospf"],
            ProtocolType.BGP: ["show bgp ipv4 unicast summary", "show bgp ipv4 unicast", "show route bgp"],
            ProtocolType.STATIC: ["show route static"],
        }
        return cmds.get(protocol, [])

    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        neighbors = []
        if protocol == ProtocolType.OSPF:
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\w+/\w+)\s+", output):
                neighbors.append({"router_id": m.group(1), "state": m.group(2)})
        elif protocol == ProtocolType.BGP:
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\d+)\s+", output):
                neighbors.append({"address": m.group(1), "remote_as": m.group(2)})
        return neighbors

    def parse_routes(self, output: str) -> list[dict[str, str]]:
        routes = []
        for m in re.finditer(r"([OSBCL])\s+(\d+\.\d+\.\d+\.\d+/\d+)\s+.*?(\d+\.\d+\.\d+\.\d+)?", output):
            routes.append({"code": m.group(1), "network": m.group(2), "next_hop": m.group(3) or ""})
        return routes
