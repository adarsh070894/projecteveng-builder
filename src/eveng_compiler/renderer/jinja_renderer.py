"""Jinja2-based configuration renderer.

This provides an alternative rendering path to the driver's built-in
render_config(). Templates can be customized per-vendor without modifying code.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, TemplateNotFound

from eveng_compiler.models.protocols import ProtocolConfig
from eveng_compiler.models.topology import Node, Topology
from eveng_compiler.models.vendor import VendorPlatform

logger = logging.getLogger(__name__)


class JinjaRenderer:
    """Renders device configurations using Jinja2 templates.

    Falls back to the vendor driver's built-in renderer if no template exists.
    """

    def __init__(self, template_dir: str | Path | None = None) -> None:
        self._template_dir = Path(template_dir) if template_dir else Path(__file__).parent.parent / "templates"
        self._env = Environment(
            loader=FileSystemLoader(str(self._template_dir)),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
            undefined=__import__("jinja2").StrictUndefined,
        )
        self._env.filters["wildcard"] = self._wildcard_filter
        self._env.filters["cidr"] = self._cidr_filter

    def render(
        self,
        node: Node,
        protocol_config: ProtocolConfig,
        topology: Topology,
    ) -> str:
        vendor_dir = node.vendor.value
        template_name = f"{vendor_dir}/base.j2"

        try:
            template = self._env.get_template(template_name)
        except TemplateNotFound:
            logger.debug("No template %s, falling back to driver renderer", template_name)
            from eveng_compiler.drivers.base import get_registry
            driver = get_registry().get(node.vendor)
            return driver.render_config(node, protocol_config, topology)

        context = self._build_context(node, protocol_config, topology)
        return template.render(**context)

    def render_protocol_block(
        self,
        vendor: VendorPlatform,
        protocol: str,
        context: dict[str, Any],
    ) -> str:
        template_name = f"{vendor.value}/{protocol}.j2"
        try:
            template = self._env.get_template(template_name)
            return template.render(**context)
        except TemplateNotFound:
            return ""

    def _build_context(
        self,
        node: Node,
        protocol_config: ProtocolConfig,
        topology: Topology,
    ) -> dict[str, Any]:
        return {
            "node": node,
            "hostname": node.name,
            "interfaces": node.interfaces,
            "loopback": node.loopback,
            "router_id": node.router_id,
            "ospf": protocol_config.ospf,
            "eigrp": protocol_config.eigrp,
            "bgp": protocol_config.bgp,
            "static": protocol_config.static,
            "protocol_config": protocol_config,
            "topology": topology,
            "links": topology.get_links_for_node(node.name),
        }

    @staticmethod
    def _wildcard_filter(network: Any) -> str:
        from ipaddress import IPv4Network
        if isinstance(network, IPv4Network):
            return str(network.hostmask)
        return str(IPv4Network(str(network)).hostmask)

    @staticmethod
    def _cidr_filter(interface: Any) -> str:
        return str(interface)
