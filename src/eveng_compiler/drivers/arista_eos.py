"""Arista EOS vendor driver with EVPN/VXLAN support."""

from __future__ import annotations

import re
from ipaddress import IPv4Network
from typing import Any

from eveng_compiler.drivers.base import VendorDriver
from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


class AristaEOSDriver(VendorDriver):
    @property
    def vendor(self) -> VendorPlatform:
        return VendorPlatform.ARISTA_EOS

    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        return f"Ethernet{port_number + 1}"

    def get_eveng_node_config(self) -> dict[str, Any]:
        return {"type": "qemu", "template": "veos", "ram": 4096, "cpu": 2, "ethernet": 8, "icon": "Switch L3.png"}

    def supports_protocol(self, protocol: ProtocolType) -> bool:
        return protocol != ProtocolType.EIGRP

    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        is_evpn = protocol_config.extra.get("evpn", False)
        role = protocol_config.extra.get("role", "")

        lines = ["!", "service routing protocols model multi-agent", "!",
                 f"hostname {node.name}", "!", "no ip domain-lookup", "!"]

        if node.loopback:
            lines += ["interface Loopback0", f" ip address {node.loopback}", " no shutdown", "!"]

        if is_evpn and role == "leaf":
            vtep_source = protocol_config.extra.get("vtep_source", "")
            lines += [
                "interface Loopback1",
                f" ip address {vtep_source}/32" if vtep_source else " ip address 10.255.1.1/32",
                " no shutdown",
                "!",
            ]

        for iface in node.interfaces:
            lines.append(self.render_interface_config(iface))

        if is_evpn and role == "leaf":
            lines.append(self._render_vxlan_config(protocol_config))

        lines.append(self.render_protocol_config(protocol_config))
        lines += ["!", "end", ""]
        return "\n".join(lines)

    def render_interface_config(self, interface: Interface) -> str:
        lines = [f"interface {interface.name}"]
        if interface.description:
            lines.append(f" description {interface.description}")
        if interface.ip_address:
            lines.append(f" ip address {interface.ip_address}")
        lines.append(" no shutdown" if interface.enabled else " shutdown")
        lines.append("!")
        return "\n".join(lines)

    def render_protocol_config(self, protocol_config: ProtocolConfig) -> str:
        lines = []
        is_evpn = protocol_config.extra.get("evpn", False)
        role = protocol_config.extra.get("role", "")

        if protocol_config.ospf:
            ospf = protocol_config.ospf
            lines.append(f"router ospf {ospf.process_id}")
            if ospf.router_id:
                lines.append(f" router-id {ospf.router_id}")
            for area in ospf.areas:
                for net in area.networks:
                    lines.append(f" network {net.network_address}/{net.prefixlen} area {area.area_id}")
            for redist in ospf.redistributions:
                lines.append(f" redistribute {redist.from_protocol.value}")
            lines.append("!")

        if protocol_config.bgp:
            bgp = protocol_config.bgp
            lines.append(f"router bgp {bgp.local_as}")
            if bgp.router_id:
                lines.append(f" router-id {bgp.router_id}")
            lines.append(" no bgp default ipv4-unicast")
            lines.append(" distance bgp 20 200 200")

            for neighbor in bgp.neighbors:
                lines.append(f" neighbor {neighbor.address} remote-as {neighbor.remote_as}")
                if neighbor.description:
                    lines.append(f" neighbor {neighbor.address} description {neighbor.description}")
                lines.append(f" neighbor {neighbor.address} send-community extended")
                if neighbor.update_source:
                    lines.append(f" neighbor {neighbor.address} update-source {neighbor.update_source}")

            lines.append(" !")
            lines.append(" address-family ipv4")
            for neighbor in bgp.neighbors:
                lines.append(f"  neighbor {neighbor.address} activate")
            for net in bgp.networks:
                lines.append(f"  network {net.network_address}/{net.prefixlen}")
            if protocol_config.ospf:
                lines.append("  redistribute ospf")
            lines.append(" !")

            if is_evpn:
                lines.append(" address-family evpn")
                for neighbor in bgp.neighbors:
                    lines.append(f"  neighbor {neighbor.address} activate")
                lines.append(" !")

                if role == "leaf":
                    vni = protocol_config.extra.get("vni", 10000)
                    vlan = protocol_config.extra.get("vlan", 100)
                    lines.append(f" vlan {vlan}")
                    lines.append(f"  rd auto")
                    lines.append(f"  route-target both {bgp.local_as}:{vni}")
                    lines.append(f"  redistribute learned")
                    lines.append(" !")

            lines.append("!")

        if protocol_config.static:
            for route in protocol_config.static.routes:
                nh = route.next_hop or route.interface or ""
                lines.append(f"ip route {route.destination} {nh}")
            lines.append("!")

        if is_evpn:
            lines.append("ip routing")
            lines.append("!")

        return "\n".join(lines)

    def _render_vxlan_config(self, protocol_config: ProtocolConfig) -> str:
        vni = protocol_config.extra.get("vni", 10000)
        vlan = protocol_config.extra.get("vlan", 100)
        vtep_source = protocol_config.extra.get("vtep_source", "")

        lines = [
            f"vlan {vlan}",
            f" name VXLAN_VNI_{vni}",
            "!",
            "interface Vxlan1",
            f" vxlan source-interface Loopback0",
            f" vxlan udp-port 4789",
            f" vxlan vlan {vlan} vni {vni}",
            f" vxlan learn-restrict any",
            "!",
        ]
        return "\n".join(lines)

    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        if protocol == ProtocolType.EVPN:
            return [
                "show bgp evpn summary",
                "show bgp evpn",
                "show vxlan vtep",
                "show vxlan vni",
                "show interfaces vxlan1",
            ]
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().get_show_commands(protocol)

    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().parse_neighbors(output, protocol)

    def parse_routes(self, output: str) -> list[dict[str, str]]:
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().parse_routes(output)
