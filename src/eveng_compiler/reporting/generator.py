"""Report generation — HTML, JSON, and PDF output."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from eveng_compiler.models.deployment import DeploymentResult, ValidationResult, ValidationStatus
from eveng_compiler.models.topology import Topology
from eveng_compiler.visualization.generator import TopologyVisualizer


class ReportGenerator:
    """Generates deployment, validation, and topology reports."""

    def __init__(self, output_dir: str | Path = "reports") -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._visualizer = TopologyVisualizer()

    def generate_deployment_report(
        self,
        topology: Topology,
        result: DeploymentResult,
        validations: list[ValidationResult] | None = None,
    ) -> dict[str, str]:
        """Generate reports in all formats. Returns dict of format -> file path."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        base_name = f"deployment_{result.deployment_id}_{timestamp}"

        paths = {}
        paths["json"] = self._generate_json_report(base_name, topology, result, validations)
        paths["html"] = self._generate_html_report(base_name, topology, result, validations)
        return paths

    def _generate_json_report(
        self,
        base_name: str,
        topology: Topology,
        result: DeploymentResult,
        validations: list[ValidationResult] | None,
    ) -> str:
        report = {
            "deployment_id": result.deployment_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": result.status.value,
            "success": result.success,
            "lab_id": result.lab_id,
            "lab_url": result.lab_url,
            "duration_seconds": result.duration_seconds,
            "summary": {
                "nodes_deployed": result.nodes_deployed,
                "links_created": result.links_created,
                "configs_pushed": result.configs_pushed,
            },
            "topology": {
                "nodes": [
                    {
                        "name": n.name,
                        "vendor": n.vendor.value,
                        "loopback": str(n.loopback) if n.loopback else None,
                        "interfaces": [
                            {"name": i.name, "ip": str(i.ip_address) if i.ip_address else None}
                            for i in n.interfaces
                        ],
                    }
                    for n in topology.nodes
                ],
                "links": [
                    {
                        "source": f"{l.source_node}:{l.source_interface}",
                        "target": f"{l.target_node}:{l.target_interface}",
                        "subnet": str(l.subnet) if l.subnet else None,
                    }
                    for l in topology.links
                ],
            },
            "validation": {
                "total": len(validations) if validations else 0,
                "passed": sum(1 for v in (validations or []) if v.status == ValidationStatus.PASS),
                "failed": sum(1 for v in (validations or []) if v.status == ValidationStatus.FAIL),
                "results": [v.model_dump(mode="json") for v in (validations or [])],
            },
            "errors": result.errors,
        }

        path = self._output_dir / f"{base_name}.json"
        path.write_text(json.dumps(report, indent=2, default=str))
        return str(path)

    def _generate_html_report(
        self,
        base_name: str,
        topology: Topology,
        result: DeploymentResult,
        validations: list[ValidationResult] | None,
    ) -> str:
        mermaid = self._visualizer.generate_mermaid(topology)

        validation_rows = ""
        for v in (validations or []):
            color = {"pass": "#d4edda", "fail": "#f8d7da", "warn": "#fff3cd", "skip": "#e2e3e5"}
            bg = color.get(v.status.value, "#ffffff")
            validation_rows += (
                f'<tr style="background:{bg}">'
                f"<td>{v.check_name}</td><td>{v.node}</td>"
                f"<td>{v.status.value.upper()}</td><td>{v.details}</td></tr>\n"
            )

        node_rows = ""
        for n in topology.nodes:
            ifaces = ", ".join(f"{i.name}={i.ip_address}" for i in n.interfaces if i.ip_address)
            node_rows += (
                f"<tr><td>{n.name}</td><td>{n.vendor.display_name}</td>"
                f"<td>{n.loopback or '-'}</td><td>{ifaces}</td></tr>\n"
            )

        html = f"""<!DOCTYPE html>
<html><head><title>Deployment Report — {result.deployment_id}</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; }}
h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
h2 {{ color: #2c3e50; margin-top: 30px; }}
table {{ border-collapse: collapse; width: 100%; margin: 15px 0; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
th {{ background: #3498db; color: white; }}
.status-pass {{ color: #27ae60; font-weight: bold; }}
.status-fail {{ color: #e74c3c; font-weight: bold; }}
.summary-box {{ display: flex; gap: 20px; margin: 20px 0; }}
.summary-card {{ background: #f8f9fa; border-radius: 8px; padding: 20px; flex: 1; text-align: center; }}
.summary-card h3 {{ margin: 0; font-size: 2em; color: #3498db; }}
.mermaid {{ background: #f8f9fa; padding: 20px; border-radius: 8px; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad:true}});</script>
</head><body>
<h1>Deployment Report</h1>
<p><strong>Deployment ID:</strong> {result.deployment_id}</p>
<p><strong>Status:</strong> <span class="status-{'pass' if result.success else 'fail'}">{result.status.value.upper()}</span></p>
<p><strong>Duration:</strong> {result.duration_seconds:.1f}s</p>
{f'<p><strong>Lab URL:</strong> <a href="{result.lab_url}">{result.lab_url}</a></p>' if result.lab_url else ''}

<div class="summary-box">
<div class="summary-card"><h3>{result.nodes_deployed}</h3><p>Nodes</p></div>
<div class="summary-card"><h3>{result.links_created}</h3><p>Links</p></div>
<div class="summary-card"><h3>{result.configs_pushed}</h3><p>Configs</p></div>
<div class="summary-card"><h3>{sum(1 for v in (validations or []) if v.status == ValidationStatus.PASS)}/{len(validations or [])}</h3><p>Validations</p></div>
</div>

<h2>Topology Diagram</h2>
<div class="mermaid">{mermaid}</div>

<h2>Nodes</h2>
<table><tr><th>Name</th><th>Vendor</th><th>Loopback</th><th>Interfaces</th></tr>
{node_rows}</table>

<h2>Validation Results</h2>
<table><tr><th>Check</th><th>Node</th><th>Status</th><th>Details</th></tr>
{validation_rows}</table>

{'<h2>Errors</h2><ul>' + ''.join(f'<li>{e}</li>' for e in result.errors) + '</ul>' if result.errors else ''}
</body></html>"""

        path = self._output_dir / f"{base_name}.html"
        path.write_text(html)
        return str(path)
