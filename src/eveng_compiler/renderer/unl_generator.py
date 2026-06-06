"""Generate EVE-NG .unl lab files (as ZIP) from compiled Topology.

EVE-NG imports labs as ZIP files containing a .unl (XML) file.
The .unl contains nodes, networks, interfaces, and base64-encoded startup configs.

In the UNL format:
- Nodes connect through networks (bridges) — this is how EVE-NG works internally
- Networks can have visibility=0 to hide them from the topology view
- When imported via ZIP file, visibility=0 works correctly (unlike the API)
- Configs are base64 encoded in the <configs> section
"""

from __future__ import annotations

import base64
import io
import math
import uuid
import zipfile
from typing import Any
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom.minidom import parseString

from eveng_compiler.drivers.base import get_registry
from eveng_compiler.models.topology import Topology


class UNLGenerator:
    """Generates EVE-NG .unl lab ZIP files from a compiled Topology."""

    def generate_zip(self, topology: Topology) -> bytes:
        """Generate a ZIP file containing the .unl lab file."""
        unl_xml = self.generate_xml(topology)
        filename = f"{topology.metadata.name}.unl"

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(filename, unl_xml)
        return zip_buffer.getvalue()

    def generate_zip_file(self, topology: Topology, output_path: str) -> str:
        """Generate a ZIP file and save to disk."""
        zip_data = self.generate_zip(topology)
        with open(output_path, "wb") as f:
            f.write(zip_data)
        return output_path

    def generate_xml(self, topology: Topology) -> str:
        """Generate the .unl XML content."""
        lab = Element("lab")
        lab.set("name", topology.metadata.name)
        lab.set("id", str(uuid.uuid4()))
        lab.set("version", "1")
        lab.set("scripttimeout", "600")
        lab.set("lock", "0")
        lab.set("author", topology.metadata.author or "eveng-compiler")

        if topology.metadata.description:
            desc = SubElement(lab, "description")
            desc.text = topology.metadata.description

        topo_elem = SubElement(lab, "topology")
        nodes_elem = SubElement(topo_elem, "nodes")
        networks_elem = SubElement(topo_elem, "networks")

        objects_elem = SubElement(lab, "objects")
        configs_elem = SubElement(objects_elem, "configs")

        driver_registry = get_registry()

        # Assign network IDs to links first
        for i, link in enumerate(topology.links):
            link.eveng_network_id = i + 1

        # Create nodes
        for idx, node in enumerate(topology.nodes):
            node_id = idx + 1
            driver = driver_registry.get(node.vendor)
            eveng_config = driver.get_eveng_node_config()

            node_elem = SubElement(nodes_elem, "node")
            node_elem.set("id", str(node_id))
            node_elem.set("name", node.name)
            node_elem.set("type", eveng_config.get("type", "qemu"))
            node_elem.set("template", eveng_config.get("template", "vios"))
            node_elem.set("image", "")
            node_elem.set("console", "telnet")
            node_elem.set("cpu", str(eveng_config.get("cpu", 1)))
            node_elem.set("cpulimit", "1")
            node_elem.set("ram", str(eveng_config.get("ram", 512)))
            node_elem.set("ethernet", str(eveng_config.get("ethernet", 4)))
            node_elem.set("uuid", str(uuid.uuid4()))
            node_elem.set("delay", "0")
            node_elem.set("icon", eveng_config.get("icon", "Router.png"))
            node_elem.set("config", "1")
            node_elem.set("left", str(node.position[0]))
            node_elem.set("top", str(node.position[1]))

            # Add interfaces with correct network_id mapping
            for iface in node.interfaces:
                iface_elem = SubElement(node_elem, "interface")
                slot = iface.eveng_interface_id if iface.eveng_interface_id is not None else 0
                iface_elem.set("id", str(slot))
                iface_elem.set("name", self._short_iface_name(iface.name))
                iface_elem.set("type", "ethernet")

                net_id = self._get_network_id_for_interface(topology, node.name, iface.name)
                iface_elem.set("network_id", str(net_id))

            # Add base64-encoded startup config
            if node.startup_config:
                config_text = self._clean_config(node.startup_config)
                config_elem = SubElement(configs_elem, "config")
                config_elem.set("id", str(node_id))
                config_elem.text = base64.b64encode(
                    config_text.encode("utf-8")
                ).decode("utf-8")

        # Create networks (bridges) — hidden from view
        for link in topology.links:
            net_id = link.eveng_network_id or 0
            if net_id == 0:
                continue

            src = topology.get_node(link.source_node)
            tgt = topology.get_node(link.target_node)
            mid_x = ((src.position[0] if src else 0) + (tgt.position[0] if tgt else 0)) // 2
            mid_y = ((src.position[1] if src else 0) + (tgt.position[1] if tgt else 0)) // 2

            net_elem = SubElement(networks_elem, "network")
            net_elem.set("id", str(net_id))
            net_elem.set("type", "bridge")
            net_elem.set("name", f"{link.source_node}-{link.target_node}")
            net_elem.set("left", str(mid_x))
            net_elem.set("top", str(mid_y))
            net_elem.set("visibility", "0")
            net_elem.set("icon", "lan.png")

        # Generate pretty XML
        raw_xml = tostring(lab, encoding="unicode")
        dom = parseString(raw_xml)
        pretty = dom.toprettyxml(indent="  ")
        # Replace the default XML declaration with EVE-NG's expected one
        lines = pretty.split("\n")
        lines[0] = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        return "\n".join(lines)

    def _short_iface_name(self, name: str) -> str:
        """Convert long interface names to EVE-NG short format."""
        replacements = [
            ("GigabitEthernet", "Gi"),
            ("FastEthernet", "Fa"),
            ("Ethernet", "Eth"),
        ]
        for full, short in replacements:
            if name.startswith(full):
                return name.replace(full, short, 1)
        return name

    def _get_network_id_for_interface(
        self, topology: Topology, node_name: str, iface_name: str
    ) -> int:
        """Find which network (link) this interface connects to."""
        for link in topology.links:
            if (link.source_node == node_name and link.source_interface == iface_name) or \
               (link.target_node == node_name and link.target_interface == iface_name):
                return link.eveng_network_id or 0
        return 0

    def _clean_config(self, config: str) -> str:
        """Clean config to avoid parser errors on vIOS."""
        lines = []
        for line in config.split("\n"):
            # Skip lines that cause parser errors on vIOS
            if "content-scan" in line:
                continue
            lines.append(line)

        # Ensure config ends properly
        text = "\n".join(lines)
        if not text.strip().endswith("end"):
            text = text.rstrip() + "\nend\n"
        return text
