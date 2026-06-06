"""Test IPAM engine."""

from __future__ import annotations

import pytest

from eveng_compiler.ipam.engine import IPAMEngine, IPAMError


class TestIPAMEngine:
    def test_allocate_loopback(self, ipam: IPAMEngine):
        lo1 = ipam.allocate_loopback("R1")
        lo2 = ipam.allocate_loopback("R2")
        assert str(lo1.ip) == "10.255.0.1"
        assert str(lo2.ip) == "10.255.0.2"
        assert lo1.network.prefixlen == 32

    def test_loopback_idempotent(self, ipam: IPAMEngine):
        lo1 = ipam.allocate_loopback("R1")
        lo1_again = ipam.allocate_loopback("R1")
        assert lo1 == lo1_again

    def test_allocate_p2p(self, ipam: IPAMEngine):
        addr1, addr2 = ipam.allocate_p2p_subnet("link1")
        assert addr1.network.prefixlen == 30
        assert addr1.ip != addr2.ip
        assert addr1.network == addr2.network

    def test_p2p_idempotent(self, ipam: IPAMEngine):
        a1, a2 = ipam.allocate_p2p_subnet("link1")
        b1, b2 = ipam.allocate_p2p_subnet("link1")
        assert a1 == b1
        assert a2 == b2

    def test_p2p_no_overlap(self, ipam: IPAMEngine):
        a1, a2 = ipam.allocate_p2p_subnet("link1")
        b1, b2 = ipam.allocate_p2p_subnet("link2")
        assert a1.network != b1.network

    def test_allocate_lan(self, ipam: IPAMEngine):
        subnet = ipam.allocate_lan_subnet("mgmt", host_count=10)
        assert subnet.num_addresses >= 12  # 10 hosts + network + broadcast

    def test_allocate_area_supernet(self, ipam: IPAMEngine):
        area0 = ipam.allocate_area_supernet(0)
        area1 = ipam.allocate_area_supernet(1)
        assert area0.prefixlen == 24
        assert area0 != area1
        assert not area0.overlaps(area1)

    def test_collision_detection(self, ipam: IPAMEngine):
        ipam.allocate_p2p_subnet("link1")
        alloc = ipam.get_allocation("link1")
        assert alloc is not None
        assert ipam.check_collision(alloc)

    def test_reset(self, ipam: IPAMEngine):
        ipam.allocate_loopback("R1")
        ipam.reset()
        assert ipam.get_summary() == {}

    def test_summary(self, ipam: IPAMEngine):
        ipam.allocate_loopback("R1")
        ipam.allocate_p2p_subnet("link1")
        summary = ipam.get_summary()
        assert len(summary) == 2
