"""Test topology compiler."""

from __future__ import annotations

import pytest

from eveng_compiler.compiler.topology_compiler import TopologyCompiler
from eveng_compiler.models.topology import TopologyIntent


class TestTopologyCompiler:
    def test_compile_basic(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        assert len(topology.nodes) == 5
        assert len(topology.links) == 5
        assert topology.metadata.name != ""

    def test_nodes_have_loopbacks(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        for node in topology.nodes:
            assert node.loopback is not None
            assert node.router_id is not None

    def test_links_have_addressing(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        for link in topology.links:
            assert link.subnet is not None
            src = topology.get_node(link.source_node)
            tgt = topology.get_node(link.target_node)
            assert src is not None
            assert tgt is not None

            src_iface = src.get_interface(link.source_interface)
            tgt_iface = tgt.get_interface(link.target_interface)
            assert src_iface is not None
            assert src_iface.ip_address is not None
            assert tgt_iface is not None
            assert tgt_iface.ip_address is not None

    def test_nodes_have_configs(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        for node in topology.nodes:
            assert node.config != ""
            assert node.name in node.config

    def test_protocol_configs_generated(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        configs = compiler.protocol_configs
        assert "R1" in configs
        assert "R4" in configs
        assert configs["R1"].ospf is not None
        assert configs["R4"].ospf is not None
        assert configs["R4"].eigrp is not None
        assert configs["R5"].eigrp is not None

    def test_redistribution_in_config(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        r4 = topology.get_node("R4")
        assert r4 is not None
        assert "redistribute" in r4.config.lower()

    def test_empty_intent_raises(self):
        compiler = TopologyCompiler()
        empty = TopologyIntent()
        with pytest.raises(ValueError, match="No nodes"):
            compiler.compile(empty)

    def test_positions_assigned(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        positions = [n.position for n in topology.nodes]
        assert all(p != (0, 0) for p in positions)

    def test_unique_addresses(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        all_ips = set()
        for node in topology.nodes:
            for iface in node.interfaces:
                if iface.ip_address:
                    ip = str(iface.ip_address.ip)
                    assert ip not in all_ips, f"Duplicate IP: {ip}"
                    all_ips.add(ip)
