"""Cisco IOS vendor driver."""

from __future__ import annotations

import re
from ipaddress import IPv4Network
from typing import Any

from eveng_compiler.drivers.base import VendorDriver
from eveng_compiler.models.protocols import (
    ProtocolConfig,
    ProtocolType,
)
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


class CiscoIOSDriver(VendorDriver):
    @property
    def vendor(self) -> VendorPlatform:
        return VendorPlatform.CISCO_IOS

    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        return f"GigabitEthernet{slot}/{port_number}"

    def get_loopback_name(self) -> str:
        return "Loopback0"

    def get_eveng_node_config(self) -> dict[str, Any]:
        return {
            "type": "qemu",
            "template": "vios",
            "ram": 512,
            "cpu": 1,
            "ethernet": 4,
            "serial": 0,
            "icon": "Router.png",
        }

    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        lines = [
            "!",
            "service timestamps debug datetime msec",
            "service timestamps log datetime msec",
            "no service password-encryption",
            "!",
            f"hostname {node.name}",
            "!",
            "no ip domain-lookup",
            "ip cef",
            "!",
        ]

        if node.loopback:
            lines += [
                f"interface {self.get_loopback_name()}",
                f" ip address {node.loopback.ip} 255.255.255.255",
                " no shutdown",
                "!",
            ]

        for iface in node.interfaces:
            lines.append(self.render_interface_config(iface))

        lines.append(self.render_protocol_config(protocol_config))

        lines += ["!", "end", ""]
        return "\n".join(lines)

    def render_interface_config(self, interface: Interface) -> str:
        lines = [f"interface {interface.name}"]
        if interface.description:
            lines.append(f" description {interface.description}")
        if interface.ip_address:
            mask = interface.ip_address.network.netmask
            lines.append(f" ip address {interface.ip_address.ip} {mask}")
        if interface.bandwidth:
            lines.append(f" bandwidth {interface.bandwidth}")
        if interface.ospf_cost:
            lines.append(f" ip ospf cost {interface.ospf_cost}")
        if interface.ospf_network_type:
            lines.append(f" ip ospf network {interface.ospf_network_type}")
        if interface.enabled:
            lines.append(" no shutdown")
        else:
            lines.append(" shutdown")
        lines.append("!")
        return "\n".join(lines)

    def render_protocol_config(self, protocol_config: ProtocolConfig) -> str:
        lines = []

        if protocol_config.ospf:
            ospf = protocol_config.ospf
            lines.append(f"router ospf {ospf.process_id}")
            if ospf.router_id:
                lines.append(f" router-id {ospf.router_id}")
            if ospf.auto_cost_reference_bandwidth:
                lines.append(f" auto-cost reference-bandwidth {ospf.auto_cost_reference_bandwidth}")
            for area in ospf.areas:
                for net in area.networks:
                    wildcard = _wildcard(net)
                    lines.append(f" network {net.network_address} {wildcard} area {area.area_id}")
                if area.area_type == "stub":
                    lines.append(f" area {area.area_id} stub")
                elif area.area_type == "nssa":
                    lines.append(f" area {area.area_id} nssa")
                elif area.area_type == "totally-stubby":
                    lines.append(f" area {area.area_id} stub no-summary")
            for p_iface in ospf.passive_interfaces:
                lines.append(f" passive-interface {p_iface}")
            for redist in ospf.redistributions:
                r_line = f" redistribute {redist.from_protocol.value}"
                if redist.subnets:
                    r_line += " subnets"
                if redist.metric_type:
                    r_line += f" metric-type {redist.metric_type}"
                if redist.route_map:
                    r_line += f" route-map {redist.route_map}"
                lines.append(r_line)
            if ospf.default_information_originate:
                lines.append(" default-information originate")
            lines.append("!")

        if protocol_config.eigrp:
            eigrp = protocol_config.eigrp
            lines.append(f"router eigrp {eigrp.as_number}")
            if eigrp.router_id:
                lines.append(f" eigrp router-id {eigrp.router_id}")
            for net in eigrp.networks:
                wildcard = _wildcard(net)
                lines.append(f" network {net.network_address} {wildcard}")
            for p_iface in eigrp.passive_interfaces:
                lines.append(f" passive-interface {p_iface}")
            for redist in eigrp.redistributions:
                r_line = f" redistribute {redist.from_protocol.value}"
                if redist.metric:
                    r_line += f" metric {redist.metric}"
                if redist.route_map:
                    r_line += f" route-map {redist.route_map}"
                lines.append(r_line)
            lines.append(" no auto-summary")
            lines.append("!")

        if protocol_config.bgp:
            bgp = protocol_config.bgp
            lines.append(f"router bgp {bgp.local_as}")
            if bgp.router_id:
                lines.append(f" bgp router-id {bgp.router_id}")
            lines.append(" bgp log-neighbor-changes")
            for net in bgp.networks:
                mask = net.netmask
                lines.append(f" network {net.network_address} mask {mask}")
            for neighbor in bgp.neighbors:
                lines.append(f" neighbor {neighbor.address} remote-as {neighbor.remote_as}")
                if neighbor.update_source:
                    lines.append(f" neighbor {neighbor.address} update-source {neighbor.update_source}")
                if neighbor.next_hop_self:
                    lines.append(f" neighbor {neighbor.address} next-hop-self")
                if neighbor.description:
                    lines.append(f" neighbor {neighbor.address} description {neighbor.description}")
                if neighbor.ebgp_multihop:
                    lines.append(f" neighbor {neighbor.address} ebgp-multihop {neighbor.ebgp_multihop}")
                if neighbor.route_reflector_client:
                    lines.append(f" neighbor {neighbor.address} route-reflector-client")
                if neighbor.password:
                    lines.append(f" neighbor {neighbor.address} password {neighbor.password}")
            for redist in bgp.redistributions:
                lines.append(f" redistribute {redist.from_protocol.value}")
            lines.append("!")

        if protocol_config.static:
            for route in protocol_config.static.routes:
                r_line = f"ip route {route.destination.network_address} {route.destination.netmask}"
                if route.next_hop:
                    r_line += f" {route.next_hop}"
                elif route.interface:
                    r_line += f" {route.interface}"
                if route.administrative_distance != 1:
                    r_line += f" {route.administrative_distance}"
                if route.tag:
                    r_line += f" tag {route.tag}"
                if route.description:
                    r_line += f" name {route.description}"
                lines.append(r_line)
            lines.append("!")

        return "\n".join(lines)

    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        cmds = {
            ProtocolType.OSPF: ["show ip ospf neighbor", "show ip ospf database", "show ip route ospf"],
            ProtocolType.EIGRP: ["show ip eigrp neighbors", "show ip eigrp topology", "show ip route eigrp"],
            ProtocolType.BGP: ["show ip bgp summary", "show ip bgp", "show ip route bgp"],
            ProtocolType.STATIC: ["show ip route static"],
        }
        return cmds.get(protocol, [])

    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        neighbors = []
        if protocol == ProtocolType.OSPF:
            for m in re.finditer(
                r"(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\w+/\w+)\s+[\d:]+\s+(\d+\.\d+\.\d+\.\d+)\s+(\S+)",
                output,
            ):
                neighbors.append({
                    "router_id": m.group(1),
                    "state": m.group(2),
                    "address": m.group(3),
                    "interface": m.group(4),
                })
        elif protocol == ProtocolType.EIGRP:
            for m in re.finditer(
                r"\d+\s+(\d+\.\d+\.\d+\.\d+)\s+(\S+)\s+",
                output,
            ):
                neighbors.append({
                    "address": m.group(1),
                    "interface": m.group(2),
                })
        elif protocol == ProtocolType.BGP:
            for m in re.finditer(
                r"(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\d+)\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+\s+(\S+)\s+(\S+)",
                output,
            ):
                neighbors.append({
                    "address": m.group(1),
                    "remote_as": m.group(2),
                    "uptime": m.group(3),
                    "state_pfx": m.group(4),
                })
        return neighbors

    def parse_routes(self, output: str) -> list[dict[str, str]]:
        routes = []
        for m in re.finditer(
            r"([OSDCBR\*]\s?\*?[EIN\d]*)\s+(\d+\.\d+\.\d+\.\d+(?:/\d+)?)\s+"
            r"(?:\[(\d+)/(\d+)\])?\s*via\s+(\d+\.\d+\.\d+\.\d+)?",
            output,
        ):
            routes.append({
                "code": m.group(1).strip(),
                "network": m.group(2),
                "ad": m.group(3) or "",
                "metric": m.group(4) or "",
                "next_hop": m.group(5) or "",
            })
        return routes

    def supports_protocol(self, protocol: ProtocolType) -> bool:
        return True


def _wildcard(network: IPv4Network) -> str:
    mask_int = int(network.netmask)
    wildcard_int = mask_int ^ 0xFFFFFFFF
    return str(IPv4Network(f"0.0.0.0/{network.prefixlen}").hostmask)
