"""Protocol module registry."""

from __future__ import annotations

from eveng_compiler.models.protocols import ProtocolType
from eveng_compiler.protocols.base import ProtocolModule


class ProtocolRegistry:
    """Registry of protocol modules, keyed by ProtocolType."""

    def __init__(self) -> None:
        self._modules: dict[ProtocolType, ProtocolModule] = {}

    def register(self, module: ProtocolModule) -> None:
        self._modules[module.protocol_type] = module

    def get(self, protocol: ProtocolType) -> ProtocolModule:
        if protocol not in self._modules:
            raise KeyError(f"No module registered for protocol: {protocol}")
        return self._modules[protocol]

    def list_protocols(self) -> list[ProtocolType]:
        return list(self._modules.keys())

    def has(self, protocol: ProtocolType) -> bool:
        return protocol in self._modules


_registry: ProtocolRegistry | None = None


def register_all_protocols() -> ProtocolRegistry:
    from eveng_compiler.protocols.ospf import OSPFModule
    from eveng_compiler.protocols.eigrp import EIGRPModule
    from eveng_compiler.protocols.bgp import BGPModule
    from eveng_compiler.protocols.static import StaticModule
    from eveng_compiler.protocols.evpn_vxlan import EVPNVXLANModule

    registry = ProtocolRegistry()
    registry.register(OSPFModule())
    registry.register(EIGRPModule())
    registry.register(BGPModule())
    registry.register(StaticModule())
    registry.register(EVPNVXLANModule())
    return registry


def get_protocol_registry() -> ProtocolRegistry:
    global _registry
    if _registry is None:
        _registry = register_all_protocols()
    return _registry
