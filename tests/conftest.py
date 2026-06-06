"""Shared test fixtures."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from unittest.mock import AsyncMock

import pytest

from eveng_compiler.config import LLMProviderType, Settings
from eveng_compiler.ipam.engine import IPAMEngine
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
    LinkIntent,
    LinkType,
    Node,
    NodeIntent,
    NodeRole,
    ProtocolIntent,
    RedistributionIntent,
    Topology,
    TopologyIntent,
    TopologyMetadata,
)
from eveng_compiler.models.vendor import VendorPlatform


@pytest.fixture
def settings() -> Settings:
    return Settings(
        eveng_host="192.168.1.1",
        llm_provider=LLMProviderType.OLLAMA,
        llm_model="llama3",
        database_url="sqlite+aiosqlite:///test.db",
    )


@pytest.fixture
def ipam() -> IPAMEngine:
    return IPAMEngine()


@pytest.fixture
def mock_llm() -> AsyncMock:
    llm = AsyncMock()
    llm.provider_name = "mock"
    llm.model_name = "mock-model"
    llm.health_check.return_value = True
    return llm


@pytest.fixture
def mock_eveng() -> AsyncMock:
    eveng = AsyncMock()
    eveng.create_lab.return_value = "/test_lab.unl"
    eveng.create_node.side_effect = lambda *a, **kw: len(kw.get("name", "")) % 10 + 1
    eveng.create_network.return_value = 1
    eveng.create_p2p_link.return_value = 1
    eveng.health_check.return_value = True
    return eveng


@pytest.fixture
def sample_intent() -> TopologyIntent:
    """4-router OSPF topology with EIGRP redistribution."""
    return TopologyIntent(
        nodes=[
            NodeIntent(name="R1", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS),
            NodeIntent(name="R2", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS),
            NodeIntent(name="R3", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS),
            NodeIntent(name="R4", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS),
            NodeIntent(name="R5", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS),
        ],
        links=[
            LinkIntent(source="R1", target="R2"),
            LinkIntent(source="R2", target="R3"),
            LinkIntent(source="R3", target="R4"),
            LinkIntent(source="R1", target="R4"),
            LinkIntent(source="R4", target="R5"),
        ],
        protocols=[
            ProtocolIntent(
                protocol="ospf",
                nodes=["R1", "R2", "R3", "R4"],
                parameters={
                    "area_map": {"R1": 0, "R2": 1, "R3": 2, "R4": 0},
                },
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


@pytest.fixture
def sample_topology() -> Topology:
    """Pre-compiled sample topology."""
    topology = Topology(
        metadata=TopologyMetadata(name="test_topology", description="Test"),
    )

    r1 = Node(
        name="R1", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS,
        loopback=IPv4Interface("10.255.0.1/32"),
        router_id=IPv4Address("10.255.0.1"),
        interfaces=[
            Interface(name="Ethernet0/0", ip_address=IPv4Interface("10.0.0.1/30"),
                      description="To R2", ospf_area=0, eveng_interface_id=0),
        ],
    )
    r2 = Node(
        name="R2", role=NodeRole.ROUTER, vendor=VendorPlatform.CISCO_IOS,
        loopback=IPv4Interface("10.255.0.2/32"),
        router_id=IPv4Address("10.255.0.2"),
        interfaces=[
            Interface(name="Ethernet0/0", ip_address=IPv4Interface("10.0.0.2/30"),
                      description="To R1", ospf_area=0, eveng_interface_id=0),
        ],
    )
    topology.nodes = [r1, r2]
    topology.links = [
        Link(source_node="R1", source_interface="Ethernet0/0",
             target_node="R2", target_interface="Ethernet0/0",
             subnet=IPv4Network("10.0.0.0/30")),
    ]
    return topology
