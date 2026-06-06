"""Test vendor drivers."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Interface, IPv4Network

import pytest

from eveng_compiler.drivers.base import get_registry
from eveng_compiler.models.protocols import (
    OSPFArea,
    OSPFConfig,
    ProtocolConfig,
    ProtocolType,
    EIGRPConfig,
    RedistributionConfig,
)
from eveng_compiler.models.topology import Interface, Node, NodeRole, Topology, TopologyMetadata
from eveng_compiler.models.vendor import VendorPlatform


@pytest.fixture
def registry():
    return get_registry()


class TestDriverRegistry:
    def test_all_vendors_registered(self, registry):
        vendors = registry.list_vendors()
        assert len(vendors) == 8
        assert VendorPlatform.CISCO_IOS in vendors
        assert VendorPlatform.JUNIPER_JUNOS in vendors
        assert VendorPlatform.NOKIA_SROS in vendors

    def test_get_driver(self, registry):
        driver = registry.get(VendorPlatform.CISCO_IOS)
        assert driver.vendor == VendorPlatform.CISCO_IOS

    def test_unknown_vendor_raises(self, registry):
        with pytest.raises(KeyError):
            registry.get("nonexistent")


class TestCiscoIOSDriver:
    def test_interface_naming(self, registry):
        driver = registry.get(VendorPlatform.CISCO_IOS)
        assert driver.get_interface_name(0) == "Ethernet0/0"
        assert driver.get_interface_name(1) == "Ethernet0/1"

    def test_render_config(self, registry, sample_topology):
        driver = registry.get(VendorPlatform.CISCO_IOS)
        node = sample_topology.nodes[0]
        pc = ProtocolConfig(
            node_name="R1",
            ospf=OSPFConfig(
                process_id=1,
                router_id=IPv4Address("10.255.0.1"),
                areas=[OSPFArea(area_id=0, networks=[IPv4Network("10.0.0.0/30")])],
            ),
        )
        config = driver.render_config(node, pc, sample_topology)
        assert "hostname R1" in config
        assert "router ospf 1" in config
        assert "10.255.0.1" in config
        assert "interface" in config.lower()

    def test_show_commands(self, registry):
        driver = registry.get(VendorPlatform.CISCO_IOS)
        cmds = driver.get_show_commands(ProtocolType.OSPF)
        assert "show ip ospf neighbor" in cmds

    def test_supports_all_protocols(self, registry):
        driver = registry.get(VendorPlatform.CISCO_IOS)
        assert driver.supports_protocol(ProtocolType.OSPF)
        assert driver.supports_protocol(ProtocolType.EIGRP)
        assert driver.supports_protocol(ProtocolType.BGP)

    def test_eveng_config(self, registry):
        driver = registry.get(VendorPlatform.CISCO_IOS)
        config = driver.get_eveng_node_config()
        assert config["type"] == "iol"
        assert config["template"] == "i86bi_linux_l3"

    def test_redistribution_render(self, registry, sample_topology):
        driver = registry.get(VendorPlatform.CISCO_IOS)
        node = sample_topology.nodes[0]
        pc = ProtocolConfig(
            node_name="R1",
            ospf=OSPFConfig(
                process_id=1,
                areas=[OSPFArea(area_id=0, networks=[IPv4Network("10.0.0.0/30")])],
                redistributions=[RedistributionConfig(from_protocol=ProtocolType.EIGRP, subnets=True)],
            ),
            eigrp=EIGRPConfig(
                as_number=100,
                networks=[IPv4Network("10.0.0.0/30")],
                redistributions=[RedistributionConfig(from_protocol=ProtocolType.OSPF, metric="1000 100 255 1 1500")],
            ),
        )
        config = driver.render_config(node, pc, sample_topology)
        assert "redistribute eigrp subnets" in config
        assert "redistribute ospf" in config


class TestJuniperJunOSDriver:
    def test_interface_naming(self, registry):
        driver = registry.get(VendorPlatform.JUNIPER_JUNOS)
        assert driver.get_interface_name(0) == "ge-0/0/0"
        assert driver.get_loopback_name() == "lo0"

    def test_no_eigrp(self, registry):
        driver = registry.get(VendorPlatform.JUNIPER_JUNOS)
        assert driver.supports_protocol(ProtocolType.EIGRP) is False
        assert driver.supports_protocol(ProtocolType.OSPF) is True


class TestNokiaSROSDriver:
    def test_interface_naming(self, registry):
        driver = registry.get(VendorPlatform.NOKIA_SROS)
        assert driver.get_interface_name(0) == "1/1/1"
        assert driver.get_loopback_name() == "system"


class TestIOSXRDriver:
    def test_interface_naming(self, registry):
        driver = registry.get(VendorPlatform.CISCO_IOSXR)
        assert driver.get_interface_name(0) == "GigabitEthernet0/0/0/0"
        assert driver.supports_protocol(ProtocolType.EIGRP) is False


class TestFRRoutingDriver:
    def test_interface_naming(self, registry):
        driver = registry.get(VendorPlatform.FRROUTING)
        assert driver.get_interface_name(0) == "eth0"
        assert driver.get_loopback_name() == "lo"
        assert driver.supports_protocol(ProtocolType.EIGRP) is True
