"""Nokia SR OS vendor driver (MD-CLI)."""

from __future__ import annotations

import re
from typing import Any

from eveng_compiler.drivers.base import VendorDriver
from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


class NokiaSROSDriver(VendorDriver):
    @property
    def vendor(self) -> VendorPlatform:
        return VendorPlatform.NOKIA_SROS

    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        return f"1/1/{port_number + 1}"

    def get_loopback_name(self) -> str:
        return "system"

    def get_eveng_node_config(self) -> dict[str, Any]:
        return {"type": "qemu", "template": "sros", "ram": 4096, "cpu": 2, "ethernet": 4, "icon": "Router.png"}

    def supports_protocol(self, protocol: ProtocolType) -> bool:
        return protocol != ProtocolType.EIGRP

    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        lines = [f'/configure system name "{node.name}"']
        if node.loopback:
            lines.append(
                f'/configure router "Base" interface "system" '
                f"ipv4 primary address {node.loopback.ip} prefix-length 32"
            )
        for iface in node.interfaces:
            lines.append(self.render_interface_config(iface))
        lines.append(self.render_protocol_config(protocol_config))
        lines.append("")
        return "\n".join(lines)

    def render_interface_config(self, interface: Interface) -> str:
        lines = [f"/configure port {interface.name} admin-state enable"]
        iface_name = f"to_{interface.description.replace('To ', '').replace(' ', '_')}" if interface.description else interface.name.replace("/", "_")
        if interface.ip_address:
            lines.append(
                f'/configure router "Base" interface "{iface_name}" '
                f"port {interface.name} "
                f"ipv4 primary address {interface.ip_address.ip} "
                f"prefix-length {interface.ip_address.network.prefixlen}"
            )
        return "\n".join(lines)

    def render_protocol_config(self, protocol_config: ProtocolConfig) -> str:
        lines = []
        if protocol_config.ospf:
            ospf = protocol_config.ospf
            lines.append(f'/configure router "Base" ospf {ospf.process_id} admin-state enable')
            if ospf.router_id:
                lines.append(f'/configure router "Base" ospf {ospf.process_id} router-id {ospf.router_id}')
            for area in ospf.areas:
                area_str = f"0.0.0.{area.area_id}"
                for iface_name in area.interfaces:
                    clean_name = iface_name.replace("/", "_")
                    lines.append(
                        f'/configure router "Base" ospf {ospf.process_id} '
                        f'area {area_str} interface "{clean_name}" '
                        f"interface-type point-to-point"
                    )
            for redist in ospf.redistributions:
                lines.append(
                    f'/configure router "Base" ospf {ospf.process_id} '
                    f"export-policy REDIST-{redist.from_protocol.value.upper()}"
                )

        if protocol_config.bgp:
            bgp = protocol_config.bgp
            lines.append(f'/configure router "Base" autonomous-system {bgp.local_as}')
            if bgp.router_id:
                lines.append(f'/configure router "Base" router-id {bgp.router_id}')
            for neighbor in bgp.neighbors:
                lines.append(
                    f'/configure router "Base" bgp neighbor {neighbor.address} '
                    f"peer-as {neighbor.remote_as}"
                )
                lines.append(
                    f'/configure router "Base" bgp neighbor {neighbor.address} '
                    f"family ipv4 true"
                )

        if protocol_config.static:
            for route in protocol_config.static.routes:
                nh = route.next_hop or "black-hole"
                lines.append(
                    f'/configure router "Base" static-routes '
                    f"route {route.destination} next-hop {nh}"
                )

        return "\n".join(lines)

    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        cmds = {
            ProtocolType.OSPF: ["show router ospf neighbor", "show router ospf database", "show router route-table protocol ospf"],
            ProtocolType.BGP: ["show router bgp summary", "show router bgp routes", "show router route-table protocol bgp"],
            ProtocolType.STATIC: ["show router route-table protocol static"],
        }
        return cmds.get(protocol, [])

    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        neighbors = []
        if protocol == ProtocolType.OSPF:
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\w+)\s+", output):
                neighbors.append({"router_id": m.group(1), "state": m.group(2)})
        elif protocol == ProtocolType.BGP:
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\s+(\d+)\s+\d+\s+\d+\s+\d+\s+\d+\s+(\S+)", output):
                neighbors.append({"address": m.group(1), "remote_as": m.group(2), "state": m.group(3)})
        return neighbors

    def parse_routes(self, output: str) -> list[dict[str, str]]:
        routes = []
        for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+/\d+)\s+\S+\s+\S+\s+(\d+\.\d+\.\d+\.\d+)?", output):
            routes.append({"network": m.group(1), "next_hop": m.group(2) or ""})
        return routes
