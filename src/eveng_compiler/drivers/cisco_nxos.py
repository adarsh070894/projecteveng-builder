"""Cisco NX-OS vendor driver."""

from __future__ import annotations

import re
from ipaddress import IPv4Network
from typing import Any

from eveng_compiler.drivers.base import VendorDriver
from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


class CiscoNXOSDriver(VendorDriver):
    @property
    def vendor(self) -> VendorPlatform:
        return VendorPlatform.CISCO_NXOS

    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        return f"Ethernet1/{port_number + 1}"

    def get_eveng_node_config(self) -> dict[str, Any]:
        return {"type": "qemu", "template": "nxosv9k", "ram": 8192, "cpu": 2, "ethernet": 8, "icon": "Switch L3.png"}

    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        lines = [f"hostname {node.name}", "!"]

        is_evpn = protocol_config.extra.get("evpn", False)
        role = protocol_config.extra.get("role", "")

        features = set()
        if protocol_config.ospf:
            features.add("feature ospf")
        if protocol_config.eigrp:
            features.add("feature eigrp")
        if protocol_config.bgp:
            features.add("feature bgp")
        if is_evpn:
            features.add("nv overlay evpn")
            features.add("feature nv overlay")
            features.add("feature vn-segment-vlan-based")
            features.add("feature interface-vlan")
        for f in sorted(features):
            lines.append(f)
        if features:
            lines.append("!")

        if node.loopback:
            lines += ["interface loopback0", f"  ip address {node.loopback.ip}/32", "  no shutdown", "!"]

        if is_evpn and role == "leaf":
            lines += ["interface loopback1", f"  ip address {node.loopback.ip}/32", "  no shutdown", "!"]

        for iface in node.interfaces:
            lines.append(self.render_interface_config(iface))

        if is_evpn and role == "leaf":
            vni = protocol_config.extra.get("vni", 10000)
            vlan = protocol_config.extra.get("vlan", 100)
            lines += [
                f"vlan {vlan}",
                f"  vn-segment {vni}",
                "!",
                "interface nve1",
                "  no shutdown",
                "  host-reachability protocol bgp",
                "  source-interface loopback1",
                f"  member vni {vni}",
                "    suppress-arp",
                "    ingress-replication protocol bgp",
                "!",
            ]

        lines.append(self.render_protocol_config(protocol_config))
        lines += ["!", "end", ""]
        return "\n".join(lines)

    def render_interface_config(self, interface: Interface) -> str:
        lines = [f"interface {interface.name}"]
        if interface.description:
            lines.append(f"  description {interface.description}")
        if interface.ip_address:
            lines.append(f"  ip address {interface.ip_address}")
        lines.append("  no shutdown" if interface.enabled else "  shutdown")
        lines.append("!")
        return "\n".join(lines)

    def render_protocol_config(self, protocol_config: ProtocolConfig) -> str:
        lines = []
        if protocol_config.ospf:
            ospf = protocol_config.ospf
            lines.append(f"router ospf {ospf.process_id}")
            if ospf.router_id:
                lines.append(f"  router-id {ospf.router_id}")
            for area in ospf.areas:
                for net in area.networks:
                    lines.append(f"  network {net.network_address}/{net.prefixlen} area {area.area_id}")
            for redist in ospf.redistributions:
                lines.append(f"  redistribute {redist.from_protocol.value} route-map PERMIT_ALL")
            lines.append("!")

        if protocol_config.eigrp:
            eigrp = protocol_config.eigrp
            lines.append(f"router eigrp {eigrp.as_number}")
            if eigrp.router_id:
                lines.append(f"  router-id {eigrp.router_id}")
            lines.append("  address-family ipv4 unicast")
            for net in eigrp.networks:
                lines.append(f"    network {net.network_address}/{net.prefixlen}")
            for redist in eigrp.redistributions:
                r = f"    redistribute {redist.from_protocol.value}"
                if redist.metric:
                    r += f" metric {redist.metric}"
                lines.append(r)
            lines.append("  !")
            lines.append("!")

        if protocol_config.bgp:
            is_evpn = protocol_config.extra.get("evpn", False)
            role = protocol_config.extra.get("role", "")
            bgp = protocol_config.bgp
            lines.append(f"router bgp {bgp.local_as}")
            if bgp.router_id:
                lines.append(f"  router-id {bgp.router_id}")
            lines.append("  address-family ipv4 unicast")
            for net in bgp.networks:
                lines.append(f"    network {net.network_address}/{net.prefixlen}")
            for redist in bgp.redistributions:
                lines.append(f"    redistribute {redist.from_protocol.value}")
            lines.append("  !")
            if is_evpn:
                lines.append("  address-family l2vpn evpn")
                lines.append("    retain route-target all")
                lines.append("  !")
            for neighbor in bgp.neighbors:
                lines.append(f"  neighbor {neighbor.address}")
                lines.append(f"    remote-as {neighbor.remote_as}")
                if neighbor.update_source:
                    lines.append(f"    update-source {neighbor.update_source}")
                if neighbor.description:
                    lines.append(f"    description {neighbor.description}")
                lines.append("    address-family ipv4 unicast")
                if neighbor.next_hop_self:
                    lines.append("      next-hop-self")
                lines.append("    !")
                if is_evpn:
                    lines.append("    address-family l2vpn evpn")
                    lines.append("      send-community extended")
                    lines.append("    !")
                lines.append("  !")
            if is_evpn and role == "leaf":
                vni = protocol_config.extra.get("vni", 10000)
                vlan = protocol_config.extra.get("vlan", 100)
                lines.append(f"  vni {vni} l2")
                lines.append(f"    rd auto")
                lines.append(f"    route-target import auto")
                lines.append(f"    route-target export auto")
                lines.append("  !")
            lines.append("!")

        if protocol_config.static:
            for route in protocol_config.static.routes:
                nh = route.next_hop or route.interface or ""
                lines.append(f"ip route {route.destination.network_address}/{route.destination.prefixlen} {nh}")
            lines.append("!")

        return "\n".join(lines)

    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        cmds = {
            ProtocolType.OSPF: ["show ip ospf neighbors", "show ip ospf database", "show ip route ospf"],
            ProtocolType.EIGRP: ["show ip eigrp neighbors", "show ip eigrp topology", "show ip route eigrp"],
            ProtocolType.BGP: ["show ip bgp summary", "show ip bgp", "show ip route bgp"],
            ProtocolType.STATIC: ["show ip route static"],
        }
        return cmds.get(protocol, [])

    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().parse_neighbors(output, protocol)

    def parse_routes(self, output: str) -> list[dict[str, str]]:
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().parse_routes(output)
