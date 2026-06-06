"""Protocol configuration models — vendor-neutral representations."""

from __future__ import annotations

from enum import Enum
from ipaddress import IPv4Address, IPv4Network
from typing import Any

from pydantic import BaseModel, Field


class ProtocolType(str, Enum):
    OSPF = "ospf"
    EIGRP = "eigrp"
    BGP = "bgp"
    STATIC = "static"
    ISIS = "isis"
    MPLS = "mpls"
    LDP = "ldp"
    EVPN = "evpn"
    VXLAN = "vxlan"


class OSPFNetworkType(str, Enum):
    BROADCAST = "broadcast"
    POINT_TO_POINT = "point-to-point"
    NBMA = "nbma"
    POINT_TO_MULTIPOINT = "point-to-multipoint"


class OSPFArea(BaseModel):
    """OSPF area definition."""
    area_id: int
    area_type: str = "standard"  # standard, stub, nssa, totally-stubby
    networks: list[IPv4Network] = Field(default_factory=list)
    interfaces: list[str] = Field(default_factory=list)
    authentication: str | None = None


class OSPFConfig(BaseModel):
    """OSPF configuration for a node."""
    process_id: int = 1
    router_id: IPv4Address | None = None
    areas: list[OSPFArea] = Field(default_factory=list)
    passive_interfaces: list[str] = Field(default_factory=list)
    default_information_originate: bool = False
    auto_cost_reference_bandwidth: int | None = None
    redistributions: list[RedistributionConfig] = Field(default_factory=list)


class EIGRPConfig(BaseModel):
    """EIGRP configuration for a node."""
    as_number: int
    router_id: IPv4Address | None = None
    networks: list[IPv4Network] = Field(default_factory=list)
    passive_interfaces: list[str] = Field(default_factory=list)
    named_mode: bool = False
    named_instance: str = ""
    k_values: tuple[int, int, int, int, int] | None = None
    redistributions: list[RedistributionConfig] = Field(default_factory=list)
    stub: bool = False


class BGPNeighbor(BaseModel):
    """BGP neighbor definition."""
    address: IPv4Address
    remote_as: int
    update_source: str | None = None
    next_hop_self: bool = False
    route_reflector_client: bool = False
    description: str = ""
    password: str | None = None
    ebgp_multihop: int | None = None
    address_families: list[str] = Field(default_factory=lambda: ["ipv4_unicast"])


class BGPConfig(BaseModel):
    """BGP configuration for a node."""
    local_as: int
    router_id: IPv4Address | None = None
    neighbors: list[BGPNeighbor] = Field(default_factory=list)
    networks: list[IPv4Network] = Field(default_factory=list)
    address_families: list[str] = Field(default_factory=lambda: ["ipv4_unicast"])
    redistributions: list[RedistributionConfig] = Field(default_factory=list)


class StaticRoute(BaseModel):
    """A single static route."""
    destination: IPv4Network
    next_hop: IPv4Address | None = None
    interface: str | None = None
    administrative_distance: int = 1
    description: str = ""
    tag: int | None = None


class StaticRoutingConfig(BaseModel):
    """Static routing configuration for a node."""
    routes: list[StaticRoute] = Field(default_factory=list)


class RedistributionConfig(BaseModel):
    """Redistribution between routing protocols."""
    from_protocol: ProtocolType
    metric: str | None = None
    metric_type: int | None = None
    route_map: str | None = None
    subnets: bool = True
    tag: int | None = None


class ProtocolConfig(BaseModel):
    """Aggregate protocol configuration for a single node."""
    node_name: str
    ospf: OSPFConfig | None = None
    eigrp: EIGRPConfig | None = None
    bgp: BGPConfig | None = None
    static: StaticRoutingConfig | None = None
    extra: dict[str, Any] = Field(default_factory=dict)

    @property
    def active_protocols(self) -> list[ProtocolType]:
        protocols = []
        if self.ospf:
            protocols.append(ProtocolType.OSPF)
        if self.eigrp:
            protocols.append(ProtocolType.EIGRP)
        if self.bgp:
            protocols.append(ProtocolType.BGP)
        if self.static:
            protocols.append(ProtocolType.STATIC)
        return protocols
