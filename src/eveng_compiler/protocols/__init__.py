"""Protocol modules for topology compilation."""

from eveng_compiler.protocols.base import ProtocolModule
from eveng_compiler.protocols.ospf import OSPFModule
from eveng_compiler.protocols.eigrp import EIGRPModule
from eveng_compiler.protocols.bgp import BGPModule
from eveng_compiler.protocols.static import StaticModule
from eveng_compiler.protocols.registry import ProtocolRegistry

__all__ = [
    "BGPModule",
    "EIGRPModule",
    "OSPFModule",
    "ProtocolModule",
    "ProtocolRegistry",
    "StaticModule",
]
