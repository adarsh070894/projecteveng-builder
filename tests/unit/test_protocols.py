"""Test protocol modules."""

from __future__ import annotations

import pytest

from eveng_compiler.compiler.topology_compiler import TopologyCompiler
from eveng_compiler.models.protocols import ProtocolType
from eveng_compiler.models.topology import TopologyIntent
from eveng_compiler.protocols.registry import get_protocol_registry


class TestProtocolRegistry:
    def test_all_protocols_registered(self):
        registry = get_protocol_registry()
        assert registry.has(ProtocolType.OSPF)
        assert registry.has(ProtocolType.EIGRP)
        assert registry.has(ProtocolType.BGP)
        assert registry.has(ProtocolType.STATIC)

    def test_list_protocols(self):
        registry = get_protocol_registry()
        protocols = registry.list_protocols()
        assert len(protocols) == 4


class TestOSPFModule:
    def test_ospf_compilation(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)
        configs = compiler.protocol_configs

        assert configs["R1"].ospf is not None
        assert configs["R1"].ospf.process_id == 1
        assert len(configs["R1"].ospf.areas) > 0

    def test_ospf_areas_assigned(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)
        configs = compiler.protocol_configs

        r1_areas = {a.area_id for a in configs["R1"].ospf.areas}
        assert 0 in r1_areas

    def test_ospf_redistribution(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)
        configs = compiler.protocol_configs

        r4_ospf = configs["R4"].ospf
        assert r4_ospf is not None
        assert len(r4_ospf.redistributions) > 0


class TestEIGRPModule:
    def test_eigrp_compilation(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)
        configs = compiler.protocol_configs

        assert configs["R5"].eigrp is not None
        assert configs["R5"].eigrp.as_number == 100

    def test_eigrp_redistribution(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)
        configs = compiler.protocol_configs

        r4_eigrp = configs["R4"].eigrp
        assert r4_eigrp is not None
        assert len(r4_eigrp.redistributions) > 0


class TestValidationChecks:
    def test_ospf_generates_checks(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        registry = get_protocol_registry()
        ospf_module = registry.get(ProtocolType.OSPF)
        checks = ospf_module.get_validation_checks(topology)
        assert len(checks) > 0

    def test_eigrp_generates_checks(self, sample_intent: TopologyIntent):
        compiler = TopologyCompiler()
        topology = compiler.compile(sample_intent)

        registry = get_protocol_registry()
        eigrp_module = registry.get(ProtocolType.EIGRP)
        checks = eigrp_module.get_validation_checks(topology)
        assert len(checks) > 0
