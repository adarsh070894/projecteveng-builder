"""Test core Pydantic models."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Interface, IPv4Network

import pytest

from eveng_compiler.models.protocols import (
    BGPConfig,
    BGPNeighbor,
    EIGRPConfig,
    OSPFArea,
    OSPFConfig,
    ProtocolConfig,
    ProtocolType,
    RedistributionConfig,
    StaticRoute,
    StaticRoutingConfig,
)
from eveng_compiler.models.topology import (
    Interface,
    Link,
    LinkType,
    Node,
    NodeRole,
    Topology,
    TopologyMetadata,
)
from eveng_compiler.models.vendor import VendorPlatform


class TestVendorPlatform:
    def test_display_name(self):
        assert VendorPlatform.CISCO_IOS.display_name == "Cisco IOS"
        assert VendorPlatform.JUNIPER_JUNOS.display_name == "Juniper JunOS"

    def test_supports_eigrp(self):
        assert VendorPlatform.CISCO_IOS.supports_eigrp is True
        assert VendorPlatform.JUNIPER_JUNOS.supports_eigrp is False
        assert VendorPlatform.CISCO_IOSXR.supports_eigrp is False
        assert VendorPlatform.FRROUTING.supports_eigrp is True

    def test_netmiko_device_type(self):
        assert VendorPlatform.CISCO_IOS.netmiko_device_type == "cisco_ios"
        assert VendorPlatform.ARISTA_EOS.netmiko_device_type == "arista_eos"


class TestNode:
    def test_create_node(self):
        node = Node(name="R1", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS)
        assert node.name == "R1"
        assert node.role == NodeRole.ROUTER
        assert node.id is not None

    def test_get_interface(self):
        node = Node(
            name="R1",
            interfaces=[
                Interface(name="Eth0/0", ip_address=IPv4Interface("10.0.0.1/30")),
                Interface(name="Eth0/1"),
            ],
        )
        assert node.get_interface("Eth0/0") is not None
        assert node.get_interface("Eth0/0").ip_address == IPv4Interface("10.0.0.1/30")
        assert node.get_interface("Eth0/2") is None

    def test_get_interfaces_in_area(self):
        node = Node(
            name="R1",
            interfaces=[
                Interface(name="Eth0/0", ospf_area=0),
                Interface(name="Eth0/1", ospf_area=1),
                Interface(name="Eth0/2", ospf_area=0),
            ],
        )
        area0 = node.get_interfaces_in_area(0)
        assert len(area0) == 2


class TestTopology:
    def test_get_node(self, sample_topology):
        assert sample_topology.get_node("R1") is not None
        assert sample_topology.get_node("R99") is None

    def test_get_links_for_node(self, sample_topology):
        links = sample_topology.get_links_for_node("R1")
        assert len(links) == 1
        assert links[0].source_node == "R1"

    def test_get_peer_interface(self, sample_topology):
        link = sample_topology.links[0]
        peer_name, peer_iface = sample_topology.get_peer_interface("R1", link)
        assert peer_name == "R2"
        assert peer_iface == "Ethernet0/0"


class TestProtocolConfig:
    def test_active_protocols(self):
        pc = ProtocolConfig(
            node_name="R1",
            ospf=OSPFConfig(process_id=1, areas=[OSPFArea(area_id=0)]),
            eigrp=EIGRPConfig(as_number=100),
        )
        assert ProtocolType.OSPF in pc.active_protocols
        assert ProtocolType.EIGRP in pc.active_protocols
        assert ProtocolType.BGP not in pc.active_protocols

    def test_ospf_config(self):
        ospf = OSPFConfig(
            process_id=1,
            router_id=IPv4Address("1.1.1.1"),
            areas=[
                OSPFArea(area_id=0, networks=[IPv4Network("10.0.0.0/24")]),
            ],
        )
        assert ospf.process_id == 1
        assert len(ospf.areas) == 1

    def test_bgp_config(self):
        bgp = BGPConfig(
            local_as=65001,
            neighbors=[
                BGPNeighbor(address=IPv4Address("10.0.0.2"), remote_as=65002),
            ],
        )
        assert bgp.local_as == 65001
        assert len(bgp.neighbors) == 1
