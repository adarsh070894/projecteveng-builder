"""End-to-end integration tests.

These tests verify the full pipeline from TopologyIntent through compilation
to config generation, without requiring EVE-NG or an LLM.
"""

from __future__ import annotations

import pytest

from eveng_compiler.compiler.topology_compiler import TopologyCompiler
from eveng_compiler.models.topology import (
    LinkIntent,
    NodeIntent,
    NodeRole,
    ProtocolIntent,
    RedistributionIntent,
    TopologyIntent,
)
from eveng_compiler.models.vendor import VendorPlatform
from eveng_compiler.visualization.generator import TopologyVisualizer


class TestEndToEndOSPFEIGRP:
    """Test the example scenario from requirements:
    4 OSPF routers in separate areas + EIGRP with redistribution.
    """

    @pytest.fixture
    def intent(self) -> TopologyIntent:
        return TopologyIntent(
            nodes=[
                NodeIntent(name="R1", vendor=VendorPlatform.CISCO_IOS),
                NodeIntent(name="R2", vendor=VendorPlatform.CISCO_IOS),
                NodeIntent(name="R3", vendor=VendorPlatform.CISCO_IOS),
                NodeIntent(name="R4", vendor=VendorPlatform.CISCO_IOS),
                NodeIntent(name="R5", vendor=VendorPlatform.CISCO_IOS),
            ],
            links=[
                LinkIntent(source="R1", target="R2"),
                LinkIntent(source="R2", target="R3"),
                LinkIntent(source="R3", target="R4"),
                LinkIntent(source="R4", target="R1"),
                LinkIntent(source="R4", target="R5"),
            ],
            protocols=[
                ProtocolIntent(
                    protocol="ospf",
                    nodes=["R1", "R2", "R3", "R4"],
                    parameters={"area_map": {"R1": 1, "R2": 2, "R3": 3, "R4": 0}},
                ),
                ProtocolIntent(
                    protocol="eigrp",
                    nodes=["R4", "R5"],
                    parameters={"as_number": 100},
                ),
            ],
            redistributions=[
                RedistributionIntent(node="R4", from_protocol="eigrp", into_protocol="ospf"),
                RedistributionIntent(node="R4", from_protocol="ospf", into_protocol="eigrp"),
            ],
            description="4 OSPF routers with EIGRP redistribution",
        )

    def test_full_compilation(self, intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(intent)

        assert len(topology.nodes) == 5
        assert len(topology.links) == 5

        for node in topology.nodes:
            assert node.loopback is not None
            assert node.config != ""
            assert f"hostname {node.name}" in node.config

    def test_ospf_config_generated(self, intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(intent)
        configs = compiler.protocol_configs

        for name in ["R1", "R2", "R3", "R4"]:
            assert configs[name].ospf is not None
            assert len(configs[name].ospf.areas) > 0

        assert configs["R5"].ospf is None

    def test_eigrp_config_generated(self, intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(intent)
        configs = compiler.protocol_configs

        assert configs["R4"].eigrp is not None
        assert configs["R5"].eigrp is not None
        assert configs["R4"].eigrp.as_number == 100

    def test_redistribution_configured(self, intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(intent)
        configs = compiler.protocol_configs

        r4 = configs["R4"]
        assert r4.ospf is not None
        assert len(r4.ospf.redistributions) > 0
        assert r4.eigrp is not None
        assert len(r4.eigrp.redistributions) > 0

    def test_no_duplicate_ips(self, intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(intent)

        ips = set()
        for node in topology.nodes:
            if node.loopback:
                ip = str(node.loopback.ip)
                assert ip not in ips, f"Duplicate loopback: {ip}"
                ips.add(ip)
            for iface in node.interfaces:
                if iface.ip_address:
                    ip = str(iface.ip_address.ip)
                    assert ip not in ips, f"Duplicate interface IP: {ip}"
                    ips.add(ip)

    def test_visualization(self, intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(intent)

        viz = TopologyVisualizer()
        dot = viz.generate_graphviz(topology)
        assert "R1" in dot
        assert "R5" in dot

        mermaid = viz.generate_mermaid(topology)
        assert "R4" in mermaid


class TestMultiVendorTopology:
    """Test with mixed vendor platforms."""

    def test_mixed_vendors(self):
        intent = TopologyIntent(
            nodes=[
                NodeIntent(name="IOS-R1", vendor=VendorPlatform.CISCO_IOS),
                NodeIntent(name="EOS-R1", vendor=VendorPlatform.ARISTA_EOS),
                NodeIntent(name="FRR-R1", vendor=VendorPlatform.FRROUTING),
            ],
            links=[
                LinkIntent(source="IOS-R1", target="EOS-R1"),
                LinkIntent(source="EOS-R1", target="FRR-R1"),
            ],
            protocols=[
                ProtocolIntent(protocol="ospf", parameters={"area": 0}),
            ],
        )

        compiler = TopologyCompiler()
        topology = compiler.compile(intent)

        assert len(topology.nodes) == 3

        ios = topology.get_node("IOS-R1")
        eos = topology.get_node("EOS-R1")
        frr = topology.get_node("FRR-R1")

        assert "hostname IOS-R1" in ios.config
        assert "hostname EOS-R1" in eos.config
        assert "hostname FRR-R1" in frr.config

        assert "Ethernet0" in ios.config
        assert "Ethernet" in eos.config
        assert "eth" in frr.config
