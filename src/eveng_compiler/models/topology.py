"""Vendor-neutral topology schema models.

This is the central data model of the system. The LLM produces TopologyIntent,
which the compiler converts to a fully-resolved Topology with addressing and
protocol configuration. No vendor-specific logic lives here.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from typing import Any

from pydantic import BaseModel, Field

from eveng_compiler.models.vendor import VendorPlatform


class NodeRole(str, Enum):
    ROUTER = "router"
    SWITCH = "switch"
    FIREWALL = "firewall"
    HOST = "host"
    BORDER = "border"
    PE = "pe"
    CE = "ce"
    P = "p"
    RR = "route_reflector"


class LinkType(str, Enum):
    P2P = "point_to_point"
    LAN = "lan"
    LOOPBACK = "loopback"
    MGMT = "management"


class Interface(BaseModel):
    """A single interface on a node."""
    name: str
    ip_address: IPv4Interface | None = None
    description: str = ""
    enabled: bool = True
    mtu: int = 1500
    bandwidth: int | None = None
    ospf_area: int | None = None
    ospf_cost: int | None = None
    ospf_network_type: str | None = None
    eigrp_as: int | None = None
    link_id: str | None = None
    eveng_interface_id: int | None = None


class Node(BaseModel):
    """A single network device in the topology."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str
    role: NodeRole = NodeRole.ROUTER
    vendor: VendorPlatform = VendorPlatform.CISCO_IOS
    image: str = ""
    ram: int = 1024
    cpu: int = 1
    interfaces: list[Interface] = Field(default_factory=list)
    loopback: IPv4Interface | None = None
    router_id: IPv4Address | None = None
    eveng_node_id: int | None = None
    config: str = ""
    startup_config: str = ""
    position: tuple[int, int] = (0, 0)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def get_interface(self, name: str) -> Interface | None:
        for iface in self.interfaces:
            if iface.name == name:
                return iface
        return None

    def get_interfaces_in_area(self, area: int) -> list[Interface]:
        return [i for i in self.interfaces if i.ospf_area == area]


class Link(BaseModel):
    """A connection between two nodes."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    link_type: LinkType = LinkType.P2P
    source_node: str
    source_interface: str
    target_node: str
    target_interface: str
    subnet: IPv4Network | None = None
    bandwidth: int | None = None
    delay: int | None = None
    description: str = ""
    eveng_network_id: int | None = None


class TopologyMetadata(BaseModel):
    """Metadata about the topology."""
    name: str = "topology"
    description: str = ""
    author: str = "eveng-compiler"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    version: str = "1.0"
    lab_id: str | None = None
    tags: list[str] = Field(default_factory=list)


class Topology(BaseModel):
    """Complete vendor-neutral topology schema.

    This is the canonical representation produced by the topology compiler
    from an LLM-generated intent. It contains everything needed to deploy
    a lab: nodes, links, protocol configs, addressing, and validation
    requirements.
    """
    metadata: TopologyMetadata = Field(default_factory=TopologyMetadata)
    nodes: list[Node] = Field(default_factory=list)
    links: list[Link] = Field(default_factory=list)

    def get_node(self, name: str) -> Node | None:
        for node in self.nodes:
            if node.name == name:
                return node
        return None

    def get_node_by_id(self, node_id: str) -> Node | None:
        for node in self.nodes:
            if node.id == node_id:
                return node
        return None

    def get_links_for_node(self, node_name: str) -> list[Link]:
        return [
            link for link in self.links
            if link.source_node == node_name or link.target_node == node_name
        ]

    def get_peer_interface(self, node_name: str, link: Link) -> tuple[str, str]:
        if link.source_node == node_name:
            return link.target_node, link.target_interface
        return link.source_node, link.source_interface


class TopologyIntent(BaseModel):
    """Raw intent parsed from natural language by the LLM.

    This is the intermediate representation before the compiler resolves
    addressing, interface names, and vendor-specific details.
    """
    nodes: list[NodeIntent] = Field(default_factory=list)
    links: list[LinkIntent] = Field(default_factory=list)
    protocols: list[ProtocolIntent] = Field(default_factory=list)
    redistributions: list[RedistributionIntent] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    description: str = ""


class NodeIntent(BaseModel):
    """LLM-produced node intent (no addressing yet)."""
    name: str
    role: NodeRole = NodeRole.ROUTER
    vendor: VendorPlatform = VendorPlatform.CISCO_IOS
    count: int = 1


class LinkIntent(BaseModel):
    """LLM-produced link intent."""
    source: str
    target: str
    link_type: LinkType = LinkType.P2P


class ProtocolIntent(BaseModel):
    """LLM-produced protocol intent."""
    protocol: str
    nodes: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)


class RedistributionIntent(BaseModel):
    """LLM-produced redistribution intent."""
    node: str
    from_protocol: str
    into_protocol: str
    metric: str | None = None
    route_map: str | None = None
