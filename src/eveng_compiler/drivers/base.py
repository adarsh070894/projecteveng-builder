"""Abstract vendor driver interface and registry."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Any

from eveng_compiler.models.protocols import (
    ProtocolConfig,
    ProtocolType,
)
from eveng_compiler.models.topology import Interface, Node, Topology
from eveng_compiler.models.vendor import VendorPlatform


class VendorDriver(ABC):
    """Abstract base class for all vendor drivers.

    Each driver encapsulates vendor-specific knowledge:
    - Interface naming conventions
    - Configuration syntax
    - Show command formats and parsing
    - EVE-NG node parameters
    """

    @property
    @abstractmethod
    def vendor(self) -> VendorPlatform:
        ...

    @abstractmethod
    def render_config(self, node: Node, protocol_config: ProtocolConfig, topology: Topology) -> str:
        ...

    @abstractmethod
    def render_interface_config(self, interface: Interface) -> str:
        ...

    @abstractmethod
    def render_protocol_config(self, protocol_config: ProtocolConfig) -> str:
        ...

    @abstractmethod
    def get_interface_name(self, port_number: int, slot: int = 0) -> str:
        ...

    @abstractmethod
    def get_show_commands(self, protocol: ProtocolType) -> list[str]:
        ...

    @abstractmethod
    def parse_neighbors(self, output: str, protocol: ProtocolType) -> list[dict[str, str]]:
        ...

    @abstractmethod
    def parse_routes(self, output: str) -> list[dict[str, str]]:
        ...

    @abstractmethod
    def get_eveng_node_config(self) -> dict[str, Any]:
        ...

    def get_loopback_name(self) -> str:
        return "Loopback0"

    def supports_protocol(self, protocol: ProtocolType) -> bool:
        return True


class DriverRegistry:
    def __init__(self) -> None:
        self._drivers: dict[VendorPlatform, VendorDriver] = {}

    def register(self, driver: VendorDriver) -> None:
        self._drivers[driver.vendor] = driver

    def get(self, vendor: VendorPlatform) -> VendorDriver:
        if vendor not in self._drivers:
            raise KeyError(f"No driver registered for vendor: {vendor}")
        return self._drivers[vendor]

    def list_vendors(self) -> list[VendorPlatform]:
        return list(self._drivers.keys())

    def has(self, vendor: VendorPlatform) -> bool:
        return vendor in self._drivers


_registry: DriverRegistry | None = None


def register_all_drivers() -> DriverRegistry:
    from eveng_compiler.drivers.cisco_ios import CiscoIOSDriver
    from eveng_compiler.drivers.cisco_iosxe import CiscoIOSXEDriver
    from eveng_compiler.drivers.cisco_iosxr import CiscoIOSXRDriver
    from eveng_compiler.drivers.cisco_nxos import CiscoNXOSDriver
    from eveng_compiler.drivers.juniper_junos import JuniperJunOSDriver
    from eveng_compiler.drivers.arista_eos import AristaEOSDriver
    from eveng_compiler.drivers.nokia_sros import NokiaSROSDriver
    from eveng_compiler.drivers.frrouting import FRRoutingDriver

    registry = DriverRegistry()
    for driver_cls in [
        CiscoIOSDriver, CiscoIOSXEDriver, CiscoIOSXRDriver, CiscoNXOSDriver,
        JuniperJunOSDriver, AristaEOSDriver, NokiaSROSDriver, FRRoutingDriver,
    ]:
        registry.register(driver_cls())
    return registry


def get_registry() -> DriverRegistry:
    global _registry
    if _registry is None:
        _registry = register_all_drivers()
    return _registry
