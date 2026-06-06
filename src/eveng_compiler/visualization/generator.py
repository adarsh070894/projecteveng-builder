"""Topology diagram generators using Graphviz, Mermaid, and NetworkX."""

from __future__ import annotations

from typing import Any

from eveng_compiler.models.topology import Topology


class TopologyVisualizer:
    """Generates topology diagrams in multiple formats."""

    def generate_graphviz(self, topology: Topology) -> str:
        lines = [
            "graph topology {",
            '  rankdir=LR;',
            '  node [shape=box, style=filled, fillcolor=lightblue];',
            '  edge [color=gray40];',
        ]

        for node in topology.nodes:
            label = f"{node.name}\\n{node.vendor.display_name}"
            if node.loopback:
                label += f"\\nLo: {node.loopback.ip}"
            lines.append(f'  "{node.name}" [label="{label}"];')

        for link in topology.links:
            label = ""
            src_node = topology.get_node(link.source_node)
            tgt_node = topology.get_node(link.target_node)
            if src_node and tgt_node:
                src_iface = src_node.get_interface(link.source_interface)
                tgt_iface = tgt_node.get_interface(link.target_interface)
                if src_iface and src_iface.ip_address:
                    label += f"{src_iface.ip_address.ip}"
                label += " -- "
                if tgt_iface and tgt_iface.ip_address:
                    label += f"{tgt_iface.ip_address.ip}"

            lines.append(f'  "{link.source_node}" -- "{link.target_node}" [label="{label}"];')

        lines.append("}")
        return "\n".join(lines)

    def generate_mermaid(self, topology: Topology) -> str:
        lines = ["graph LR"]

        for node in topology.nodes:
            label = f"{node.name}<br/>{node.vendor.display_name}"
            lines.append(f"  {node.name}[{label}]")

        for link in topology.links:
            src = link.source_node
            tgt = link.target_node
            label = f"{link.source_interface} -- {link.target_interface}"
            lines.append(f"  {src} --- |{label}| {tgt}")

        return "\n".join(lines)

    def generate_networkx_data(self, topology: Topology) -> dict[str, Any]:
        """Generate a NetworkX-compatible JSON structure."""
        nodes = []
        for node in topology.nodes:
            nodes.append({
                "id": node.name,
                "vendor": node.vendor.value,
                "loopback": str(node.loopback) if node.loopback else None,
                "role": node.role.value,
                "position": list(node.position),
            })

        edges = []
        for link in topology.links:
            edges.append({
                "source": link.source_node,
                "target": link.target_node,
                "source_interface": link.source_interface,
                "target_interface": link.target_interface,
                "subnet": str(link.subnet) if link.subnet else None,
            })

        return {"nodes": nodes, "edges": edges}

    def render_graphviz_png(self, topology: Topology, output_path: str) -> str:
        """Render topology to PNG using graphviz library."""
        try:
            import graphviz
            dot_source = self.generate_graphviz(topology)
            src = graphviz.Source(dot_source)
            rendered = src.render(output_path, format="png", cleanup=True)
            return rendered
        except ImportError:
            dot_source = self.generate_graphviz(topology)
            dot_path = f"{output_path}.dot"
            with open(dot_path, "w") as f:
                f.write(dot_source)
            return dot_path
