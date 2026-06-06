# EVE-NG Topology Compiler — Step-by-Step Usage Guide

## Prerequisites

| Component | Requirement |
|-----------|-------------|
| Python | 3.12+ |
| EVE-NG | Community or Pro, accessible via HTTPS API |
| LLM | Ollama (local), or API key for Claude/OpenAI |
| PostgreSQL | Optional — only needed for deployment history |
| OS | Linux, macOS, or Windows (WSL recommended) |

---

## Step 1: Install

```bash
cd ~/projecteveng

# Create virtual environment
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows PowerShell

# Install the package
pip install -e ".[dev]"

# Install LLM provider (pick one or more)
pip install -e ".[all-llm]"      # Both Claude + OpenAI SDKs
# OR
pip install anthropic             # Claude only
# OR
pip install openai                # OpenAI only
# OR nothing extra needed for Ollama (uses httpx, already included)
```

---

## Step 2: Configure

```bash
# Copy the example config
cp .env.example .env
```

Edit `.env` with your settings:

```env
# ── EVE-NG Connection ──
ETC_EVENG_HOST=192.168.1.1          # Your EVE-NG server IP
ETC_EVENG_PORT=443
ETC_EVENG_USERNAME=admin
ETC_EVENG_PASSWORD=eve

# ── LLM Provider (pick one) ──

# Option A: Ollama (local, free, recommended to start)
ETC_LLM_PROVIDER=ollama
ETC_LLM_MODEL=llama3
ETC_OLLAMA_BASE_URL=http://localhost:11434

# Option B: Claude
# ETC_LLM_PROVIDER=claude
# ETC_LLM_MODEL=claude-sonnet-4-20250514
# ETC_ANTHROPIC_API_KEY=sk-ant-...

# Option C: OpenAI
# ETC_LLM_PROVIDER=openai
# ETC_LLM_MODEL=gpt-4o
# ETC_OPENAI_API_KEY=sk-...
```

If using Ollama, make sure it's running and has a model pulled:

```bash
ollama pull llama3
ollama serve    # if not already running
```

---

## Step 3: Start the API Server

```bash
# From the project root
python -m eveng_compiler.main

# Or with uvicorn directly
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080 --reload
```

You should see:
```
INFO  Starting EVE-NG Topology Compiler v1.0.0
INFO  LLM provider: ollama, model: llama3
INFO  EVE-NG host: 192.168.1.1:443
INFO  Uvicorn running on http://0.0.0.0:8080
```

Open **http://localhost:8080/docs** in your browser — this is the interactive Swagger UI.

---

## Step 4: Verify Health

```bash
curl http://localhost:8080/api/v1/health | python -m json.tool
```

Expected output:
```json
{
    "status": "ok",
    "version": "1.0.0",
    "eveng_connected": true,
    "llm_available": true,
    "database_connected": false,
    "uptime_seconds": 12.5
}
```

If `eveng_connected` is `false`, check your EVE-NG IP/credentials in `.env`.
If `llm_available` is `false`, check your LLM provider is running.

---

## Step 5: Create Your First Topology

### 5a. Simple OSPF Topology

```bash
curl -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 routers running OSPF in area 0 connected in a triangle",
    "vendor": "cisco_ios",
    "validate": true
  }'
```

### 5b. The Full Example — OSPF Multi-Area + EIGRP Redistribution

```bash
curl -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 4 OSPF routers. Each router in a different area. Connect them through area 0. Add a fifth router running EIGRP AS 100. Perform mutual redistribution at the border router between OSPF and EIGRP.",
    "vendor": "cisco_ios",
    "validate": true
  }'
```

### 5c. Multi-Vendor Topology

```bash
curl -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create a BGP network with 3 routers. R1 is Cisco IOS in AS 65001, R2 is Arista EOS in AS 65002, R3 is Juniper JunOS in AS 65003. Full mesh eBGP between all routers.",
    "vendor": "cisco_ios"
  }'
```

### 5d. Dry Run (no EVE-NG needed)

Add `"dry_run": true` to test the pipeline without deploying:

```bash
curl -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 2 routers with OSPF area 0 and a static default route on R1",
    "vendor": "cisco_ios",
    "dry_run": true
  }'
```

This returns the full topology schema with IPs, configs, and links — without touching EVE-NG.

---

## Step 6: Read the Response

The API returns:

```json
{
    "deployment_id": "a1b2c3d4e5f6",
    "status": "completed",
    "message": "Deployed: 5 nodes, 5 links",
    "lab_id": "/test_lab.unl",
    "lab_url": "https://192.168.1.1:443/legacy/lab//test_lab.unl",
    "topology_schema": {
        "metadata": { "name": "EIGRP_OSPF_5nodes", ... },
        "nodes": [
            {
                "name": "R1",
                "vendor": "cisco_ios",
                "loopback": "10.255.0.1/32",
                "interfaces": [
                    { "name": "Ethernet0/0", "ip_address": "10.0.0.1/30" }
                ],
                "config": "hostname R1\n..."
            }
        ],
        "links": [
            {
                "source_node": "R1",
                "source_interface": "Ethernet0/0",
                "target_node": "R2",
                "target_interface": "Ethernet0/0",
                "subnet": "10.0.0.0/30"
            }
        ]
    },
    "errors": []
}
```

---

## Step 7: Check Deployment Status

```bash
# Use the deployment_id from the response
curl http://localhost:8080/api/v1/topology/a1b2c3d4e5f6 | python -m json.tool
```

---

## Step 8: View Validation Report

```bash
curl http://localhost:8080/api/v1/topology/a1b2c3d4e5f6/validation | python -m json.tool
```

Output:
```json
{
    "deployment_id": "a1b2c3d4e5f6",
    "overall_status": "pass",
    "total_checks": 12,
    "passed": 11,
    "failed": 0,
    "warnings": 1,
    "results": [
        {
            "check_name": "ospf_neighbor_R1_R2",
            "status": "pass",
            "node": "R1",
            "details": "OSPF neighbor R2 found"
        }
    ]
}
```

---

## Step 9: Get the Topology Schema (for diagrams)

```bash
curl http://localhost:8080/api/v1/topology/a1b2c3d4e5f6/schema | python -m json.tool
```

---

## Step 10: Rollback if Needed

```bash
curl -X POST http://localhost:8080/api/v1/topology/a1b2c3d4e5f6/rollback \
  -H "Content-Type: application/json" \
  -d '{"deployment_id": "a1b2c3d4e5f6"}'
```

This stops all nodes and deletes the lab from EVE-NG.

---

## Step 11: List Existing Labs

```bash
curl http://localhost:8080/api/v1/labs | python -m json.tool
```

---

## Using the Swagger UI

Instead of curl, you can use the built-in interactive docs:

1. Open **http://localhost:8080/docs**
2. Click **POST /api/v1/topology**
3. Click **Try it out**
4. Paste your JSON body
5. Click **Execute**
6. See the response inline

---

## Using via Python Script

```python
import asyncio
from eveng_compiler.config import get_settings
from eveng_compiler.llm.factory import LLMProviderFactory
from eveng_compiler.eveng.client import EVENGClient
from eveng_compiler.orchestrator.graph import run_workflow

async def main():
    settings = get_settings()
    llm = LLMProviderFactory.create_provider(settings)
    
    async with EVENGClient.from_settings(settings) as eveng:
        result = await run_workflow(
            prompt="Create 3 OSPF routers in area 0 with a hub-and-spoke topology",
            llm=llm,
            eveng=eveng,
            settings=settings,
            vendor="cisco_ios",
            dry_run=False,
            validate=True,
        )
        
        topology = result["topology"]
        print(f"Lab: {result['deployment_result'].lab_url}")
        print(f"Nodes: {len(topology.nodes)}")
        
        for node in topology.nodes:
            print(f"\n{'='*40}")
            print(f"  {node.name} ({node.vendor.display_name})")
            print(f"  Loopback: {node.loopback}")
            for iface in node.interfaces:
                print(f"  {iface.name}: {iface.ip_address}")

asyncio.run(main())
```

---

## Using the Compiler Directly (No LLM, No EVE-NG)

If you want to skip the LLM and build topologies programmatically:

```python
from eveng_compiler.compiler.topology_compiler import TopologyCompiler
from eveng_compiler.models.topology import (
    TopologyIntent, NodeIntent, LinkIntent, ProtocolIntent, RedistributionIntent,
)
from eveng_compiler.models.vendor import VendorPlatform
from eveng_compiler.visualization.generator import TopologyVisualizer

# Define the intent manually
intent = TopologyIntent(
    nodes=[
        NodeIntent(name="R1", vendor=VendorPlatform.CISCO_IOS),
        NodeIntent(name="R2", vendor=VendorPlatform.CISCO_IOS),
        NodeIntent(name="R3", vendor=VendorPlatform.JUNIPER_JUNOS),
    ],
    links=[
        LinkIntent(source="R1", target="R2"),
        LinkIntent(source="R2", target="R3"),
    ],
    protocols=[
        ProtocolIntent(protocol="ospf", parameters={"area": 0}),
    ],
)

# Compile
compiler = TopologyCompiler()
topology = compiler.compile(intent)

# Print configs
for node in topology.nodes:
    print(f"\n{'='*50}")
    print(f"  {node.name} — {node.vendor.display_name}")
    print(f"{'='*50}")
    print(node.config)

# Generate diagram
viz = TopologyVisualizer()
print("\n--- Graphviz DOT ---")
print(viz.generate_graphviz(topology))

print("\n--- Mermaid ---")
print(viz.generate_mermaid(topology))
```

---

## Running Tests

```bash
# All tests
pytest

# Unit tests only
pytest tests/unit/ -v

# Specific test file
pytest tests/unit/test_compiler.py -v

# With coverage
pytest --cov=eveng_compiler --cov-report=term-missing
```

---

## Docker Deployment

```bash
cd docker

# Start everything (app + PostgreSQL + Ollama)
docker compose up -d

# Pull a model into Ollama
docker compose exec ollama ollama pull llama3

# View logs
docker compose logs -f compiler

# Stop
docker compose down
```

---

## Available Vendors

| Vendor | Config Key | EIGRP Support | EVE-NG Template |
|--------|-----------|---------------|-----------------|
| Cisco IOS | `cisco_ios` | Yes | i86bi_linux_l3 (IOL) |
| Cisco IOS-XE | `cisco_iosxe` | Yes | csr1000v |
| Cisco IOS-XR | `cisco_iosxr` | No | xrv9k |
| Cisco NX-OS | `cisco_nxos` | Yes | nxosv9k |
| Juniper JunOS | `juniper_junos` | No | vmx |
| Arista EOS | `arista_eos` | No | veos |
| Nokia SR OS | `nokia_sros` | No | sros |
| FRRouting | `frrouting` | Yes | linux |

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| EVE-NG connection refused | Check `ETC_EVENG_HOST`, ensure HTTPS API is enabled |
| LLM timeout | Increase `ETC_LLM_MAX_TOKENS`, check Ollama is running |
| Node won't start in EVE-NG | Verify the image exists on EVE-NG server |
| Validation fails | Wait longer for convergence: increase `ETC_DEPLOY_CONVERGENCE_WAIT` |
| EIGRP on unsupported vendor | The system auto-skips EIGRP on JunOS/Nokia/EOS/IOS-XR |
| Import errors | Run `pip install -e ".[dev,all-llm]"` to install all deps |
