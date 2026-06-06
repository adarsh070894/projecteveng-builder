"""Post-deployment validation engine.

Connects to deployed nodes via Netmiko and runs show commands to verify
protocol convergence, neighbor formation, and route presence.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from eveng_compiler.drivers.base import get_registry
from eveng_compiler.models.deployment import ValidationResult, ValidationStatus
from eveng_compiler.models.protocols import ProtocolConfig, ProtocolType
from eveng_compiler.models.topology import Node, Topology

logger = logging.getLogger(__name__)


class ValidationEngine:
    """Validates deployed topology by running show commands on nodes."""

    def __init__(
        self,
        eveng_host: str = "",
        base_console_port: int = 32769,
        username: str = "admin",
        password: str = "admin",
    ) -> None:
        self._eveng_host = eveng_host
        self._base_console_port = base_console_port
        self._username = username
        self._password = password

    async def validate_topology(
        self,
        topology: Topology,
        protocol_configs: dict[str, ProtocolConfig],
    ) -> list[ValidationResult]:
        results: list[ValidationResult] = []

        for node in topology.nodes:
            pc = protocol_configs.get(node.name, ProtocolConfig(node_name=node.name))

            results.extend(await self._validate_interfaces(node, topology))

            if pc.ospf:
                results.extend(await self._validate_ospf(node, topology))

            if pc.eigrp:
                results.extend(await self._validate_eigrp(node, topology))

            if pc.bgp:
                results.extend(await self._validate_bgp(node, topology, pc))

        return results

    async def _validate_interfaces(
        self, node: Node, topology: Topology
    ) -> list[ValidationResult]:
        results: list[ValidationResult] = []
        driver = get_registry().get(node.vendor)

        output = await self._exec_command(node, "show ip interface brief")
        if output is None:
            results.append(ValidationResult(
                check_name=f"interface_check_{node.name}",
                status=ValidationStatus.SKIP,
                node=node.name,
                details="Could not connect to node",
            ))
            return results

        for iface in node.interfaces:
            if iface.ip_address:
                ip_str = str(iface.ip_address.ip)
                if ip_str in output:
                    results.append(ValidationResult(
                        check_name=f"iface_ip_{node.name}_{iface.name}",
                        status=ValidationStatus.PASS,
                        node=node.name,
                        details=f"Interface {iface.name} has IP {ip_str}",
                        expected=ip_str,
                        actual=ip_str,
                    ))
                else:
                    results.append(ValidationResult(
                        check_name=f"iface_ip_{node.name}_{iface.name}",
                        status=ValidationStatus.FAIL,
                        node=node.name,
                        details=f"Interface {iface.name} missing IP {ip_str}",
                        expected=ip_str,
                        actual="not found",
                        evidence=output[:500],
                    ))

            if "up" in output.lower():
                results.append(ValidationResult(
                    check_name=f"iface_status_{node.name}_{iface.name}",
                    status=ValidationStatus.PASS,
                    node=node.name,
                    details=f"Interface {iface.name} is up",
                ))

        return results

    async def _validate_ospf(
        self, node: Node, topology: Topology
    ) -> list[ValidationResult]:
        results: list[ValidationResult] = []
        driver = get_registry().get(node.vendor)
        commands = driver.get_show_commands(ProtocolType.OSPF)

        neighbor_output = await self._exec_command(node, commands[0] if commands else "show ip ospf neighbor")
        if neighbor_output is None:
            results.append(ValidationResult(
                check_name=f"ospf_neighbors_{node.name}",
                status=ValidationStatus.SKIP,
                node=node.name,
                details="Could not connect to node",
            ))
            return results

        neighbors = driver.parse_neighbors(neighbor_output, ProtocolType.OSPF)
        expected_peers = self._get_expected_peers(node, topology, "ospf")

        for peer_name in expected_peers:
            peer = topology.get_node(peer_name)
            if not peer or not peer.router_id:
                continue

            found = any(
                n.get("router_id") == str(peer.router_id)
                or n.get("address", "") in self._get_node_ips(peer)
                for n in neighbors
            )

            results.append(ValidationResult(
                check_name=f"ospf_neighbor_{node.name}_{peer_name}",
                status=ValidationStatus.PASS if found else ValidationStatus.FAIL,
                node=node.name,
                details=f"OSPF neighbor {peer_name}" + (" found" if found else " NOT found"),
                expected=str(peer.router_id),
                actual=str(neighbors),
                evidence=neighbor_output[:500],
            ))

        route_output = await self._exec_command(
            node, commands[2] if len(commands) > 2 else "show ip route ospf"
        )
        if route_output and "O" in route_output:
            results.append(ValidationResult(
                check_name=f"ospf_routes_{node.name}",
                status=ValidationStatus.PASS,
                node=node.name,
                details="OSPF routes present in routing table",
            ))
        else:
            results.append(ValidationResult(
                check_name=f"ospf_routes_{node.name}",
                status=ValidationStatus.FAIL,
                node=node.name,
                details="No OSPF routes in routing table",
                evidence=(route_output or "")[:500],
            ))

        return results

    async def _validate_eigrp(
        self, node: Node, topology: Topology
    ) -> list[ValidationResult]:
        results: list[ValidationResult] = []
        driver = get_registry().get(node.vendor)
        commands = driver.get_show_commands(ProtocolType.EIGRP)

        neighbor_output = await self._exec_command(
            node, commands[0] if commands else "show ip eigrp neighbors"
        )
        if neighbor_output is None:
            results.append(ValidationResult(
                check_name=f"eigrp_neighbors_{node.name}",
                status=ValidationStatus.SKIP,
                node=node.name,
                details="Could not connect to node",
            ))
            return results

        neighbors = driver.parse_neighbors(neighbor_output, ProtocolType.EIGRP)
        expected_peers = self._get_expected_peers(node, topology, "eigrp")

        for peer_name in expected_peers:
            peer = topology.get_node(peer_name)
            if not peer:
                continue

            peer_ips = self._get_node_ips(peer)
            found = any(n.get("address", "") in peer_ips for n in neighbors)

            results.append(ValidationResult(
                check_name=f"eigrp_neighbor_{node.name}_{peer_name}",
                status=ValidationStatus.PASS if found else ValidationStatus.FAIL,
                node=node.name,
                details=f"EIGRP neighbor {peer_name}" + (" found" if found else " NOT found"),
                evidence=neighbor_output[:500],
            ))

        return results

    async def _validate_bgp(
        self, node: Node, topology: Topology, pc: ProtocolConfig
    ) -> list[ValidationResult]:
        results: list[ValidationResult] = []
        driver = get_registry().get(node.vendor)
        commands = driver.get_show_commands(ProtocolType.BGP)

        summary_output = await self._exec_command(
            node, commands[0] if commands else "show ip bgp summary"
        )
        if summary_output is None:
            results.append(ValidationResult(
                check_name=f"bgp_summary_{node.name}",
                status=ValidationStatus.SKIP,
                node=node.name,
                details="Could not connect to node",
            ))
            return results

        if pc.bgp:
            for neighbor in pc.bgp.neighbors:
                addr = str(neighbor.address)
                if addr in summary_output:
                    state_match = re.search(
                        rf"{re.escape(addr)}\s+.*?(\d+|Idle|Active|Connect|OpenSent|OpenConfirm|Established)\s*$",
                        summary_output,
                        re.MULTILINE,
                    )
                    state = state_match.group(1) if state_match else "unknown"

                    is_established = state.isdigit() or state == "Established"
                    results.append(ValidationResult(
                        check_name=f"bgp_neighbor_{node.name}_{addr}",
                        status=ValidationStatus.PASS if is_established else ValidationStatus.WARN,
                        node=node.name,
                        details=f"BGP neighbor {addr} state: {state}",
                        expected="Established",
                        actual=state,
                        evidence=summary_output[:500],
                    ))
                else:
                    results.append(ValidationResult(
                        check_name=f"bgp_neighbor_{node.name}_{addr}",
                        status=ValidationStatus.FAIL,
                        node=node.name,
                        details=f"BGP neighbor {addr} not found in summary",
                        evidence=summary_output[:500],
                    ))

        return results

    def _get_expected_peers(
        self, node: Node, topology: Topology, protocol: str
    ) -> list[str]:
        peers = []
        for link in topology.get_links_for_node(node.name):
            peer_name, _ = topology.get_peer_interface(node.name, link)
            peer = topology.get_node(peer_name)
            if not peer:
                continue

            if protocol == "ospf":
                if any(i.ospf_area is not None for i in peer.interfaces):
                    peers.append(peer_name)
            elif protocol == "eigrp":
                if any(i.eigrp_as is not None for i in peer.interfaces):
                    peers.append(peer_name)
            else:
                peers.append(peer_name)

        return peers

    def _get_node_ips(self, node: Node) -> set[str]:
        ips = set()
        for iface in node.interfaces:
            if iface.ip_address:
                ips.add(str(iface.ip_address.ip))
        if node.loopback:
            ips.add(str(node.loopback.ip))
        return ips

    async def _exec_command(self, node: Node, command: str) -> str | None:
        """Execute a show command on a node via Netmiko."""
        try:
            from netmiko import ConnectHandler

            console_port = self._base_console_port + (node.eveng_node_id or 0)
            device = {
                "device_type": node.vendor.netmiko_device_type,
                "host": self._eveng_host,
                "port": console_port,
                "username": self._username,
                "password": self._password,
                "timeout": 15,
            }

            def _connect_and_run() -> str:
                with ConnectHandler(**device) as conn:
                    return conn.send_command(command, read_timeout=10)

            loop = asyncio.get_event_loop()
            output = await loop.run_in_executor(None, _connect_and_run)
            return output

        except Exception as e:
            logger.warning("Failed to execute '%s' on %s: %s", command, node.name, e)
            return None
