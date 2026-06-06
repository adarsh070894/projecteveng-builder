"""Test topology visualization."""

from __future__ import annotations

import pytest

from eveng_compiler.visualization.generator import TopologyVisualizer


class TestTopologyVisualizer:
    def test_graphviz_generation(self, sample_topology):
        viz = TopologyVisualizer()
        dot = viz.generate_graphviz(sample_topology)
        assert "graph topology" in dot
        assert "R1" in dot
        assert "R2" in dot
        assert "--" in dot

    def test_mermaid_generation(self, sample_topology):
        viz = TopologyVisualizer()
        mermaid = viz.generate_mermaid(sample_topology)
        assert "graph LR" in mermaid
        assert "R1" in mermaid
        assert "R2" in mermaid

    def test_networkx_data(self, sample_topology):
        viz = TopologyVisualizer()
        data = viz.generate_networkx_data(sample_topology)
        assert len(data["nodes"]) == 2
        assert len(data["edges"]) == 1
        assert data["nodes"][0]["id"] == "R1"
