"""FRRouting vendor driver (vtysh configuration)."""

from __future__ import annotations

import re
from ipaddress import IPv4Network
from typing import Any

from eveng_compiler.drivers.base import VendorDriver
from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


def _wildcard(network: IPv4Network) -> str:
    return str(network.hostmask)


class FRRoutingDriver(VendorDriver):
    @property
    def vendor(self) -> VendorPlatform:
        return VendorPlatform.FRROUTING

    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        return f"eth{port_number}"

    def get_loopback_name(self) -> str:
        return "lo"

    def get_eveng_node_config(self) -> dict[str, Any]:
        return {"type": "qemu", "template": "linux", "ram": 512, "cpu": 1, "ethernet": 4, "icon": "Router.png"}

    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        lines = [
            "frr version 8.5",
            "frr defaults traditional",
            f"hostname {node.name}",
            "no ipv6 forwarding",
            "!",
        ]
        if node.loopback:
            lines += [f"interface lo", f" ip address {node.loopback}", "!", ]
        for iface in node.interfaces:
            lines.append(self.render_interface_config(iface))
        lines.append(self.render_protocol_config(protocol_config))
        lines += ["!", "line vty", "!", ""]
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
        # FRR config syntax is nearly identical to Cisco IOS
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().render_protocol_config(protocol_config)

    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().get_show_commands(protocol)

    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().parse_neighbors(output, protocol)

    def parse_routes(self, output: str) -> list[dict[str, str]]:
        from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
        return CiscoIOSDriver().parse_routes(output)
