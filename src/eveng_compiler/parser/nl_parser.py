"""Natural language → TopologyIntent parser using pluggable LLM."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from eveng_compiler.models.topology import (
    LinkIntent,
    LinkType,
    NodeIntent,
    NodeRole,
    ProtocolIntent,
    RedistributionIntent,
    TopologyIntent,
)
from eveng_compiler.models.vendor import VendorPlatform

if TYPE_CHECKING:
    from eveng_compiler.llm.base import LLMProvider

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a network topology compiler. Your job is to convert natural language
network topology descriptions into structured JSON.

You must extract:
1. Nodes: individual routers/switches with names, roles, and vendor types.
2. Links: connections between nodes.
3. Protocols: routing protocols running on each node with parameters.
4. Redistributions: protocol redistribution requirements.

Rules:
- Generate unique router names (R1, R2, R3, etc.) if not specified.
- Default vendor is cisco_ios unless specified.
- Default role is router unless specified.
- For OSPF, extract area assignments. If "each in different areas", assign area 0, 1, 2, etc.
  The router connecting areas must be in area 0 (ABR).
- For EIGRP, extract AS number (default 100).
- For BGP, extract AS numbers per node.
- For redistribution, identify the border node and the protocols being redistributed.
- All links default to point_to_point type.
- Create links between nodes that need direct connectivity.

Be precise. Extract exactly what is described, no more, no less.
"""


class ParsedTopology(BaseModel):
    """LLM output schema for topology parsing."""
    nodes: list[ParsedNode] = Field(default_factory=list)
    links: list[ParsedLink] = Field(default_factory=list)
    protocols: list[ParsedProtocol] = Field(default_factory=list)
    redistributions: list[ParsedRedistribution] = Field(default_factory=list)
    description: str = ""


class ParsedNode(BaseModel):
    name: str
    role: str = "router"
    vendor: str = "cisco_ios"


class ParsedLink(BaseModel):
    source: str
    target: str
    link_type: str = "point_to_point"


class ParsedProtocol(BaseModel):
    protocol: str
    nodes: list[str] = Field(default_factory=list)
    parameters: dict = Field(default_factory=dict)


class ParsedRedistribution(BaseModel):
    node: str
    from_protocol: str
    into_protocol: str
    metric: str | None = None


class NLParser:
    """Converts natural language to TopologyIntent using an LLM provider."""

    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def parse(self, prompt: str, default_vendor: VendorPlatform = VendorPlatform.CISCO_IOS) -> TopologyIntent:
        logger.info("Parsing topology request: %s", prompt[:100])

        user_prompt = (
            f"Convert this network topology request to JSON:\n\n"
            f"\"{prompt}\"\n\n"
            f"Default vendor platform: {default_vendor.value}\n"
        )

        parsed = await self._llm.generate_structured(
            prompt=user_prompt,
            response_model=ParsedTopology,
            system_prompt=SYSTEM_PROMPT,
        )

        intent = self._convert_to_intent(parsed, default_vendor)
        intent.description = prompt
        return intent

    def _convert_to_intent(
        self, parsed: ParsedTopology, default_vendor: VendorPlatform
    ) -> TopologyIntent:
        nodes = []
        for pn in parsed.nodes:
            try:
                vendor = VendorPlatform(pn.vendor)
            except ValueError:
                vendor = default_vendor
            try:
                role = NodeRole(pn.role)
            except ValueError:
                role = NodeRole.ROUTER

            nodes.append(NodeIntent(name=pn.name, role=role, vendor=vendor))

        links = []
        for pl in parsed.links:
            try:
                lt = LinkType(pl.link_type)
            except ValueError:
                lt = LinkType.P2P
            links.append(LinkIntent(source=pl.source, target=pl.target, link_type=lt))

        protocols = []
        for pp in parsed.protocols:
            protocols.append(ProtocolIntent(
                protocol=pp.protocol,
                nodes=pp.nodes,
                parameters=pp.parameters,
            ))

        redistributions = []
        for pr in parsed.redistributions:
            redistributions.append(RedistributionIntent(
                node=pr.node,
                from_protocol=pr.from_protocol,
                into_protocol=pr.into_protocol,
                metric=pr.metric,
            ))

        return TopologyIntent(
            nodes=nodes,
            links=links,
            protocols=protocols,
            redistributions=redistributions,
            description=parsed.description,
        )
