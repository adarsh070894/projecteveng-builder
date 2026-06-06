# EVE-NG Topology Compiler — Architecture Document

## System Overview

The EVE-NG Topology Compiler is an AI-powered platform that converts natural
language network topology descriptions into fully deployed, configured, and
validated EVE-NG labs.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PRESENTATION LAYER                          │
│  FastAPI REST API │ Swagger UI │ CLI (future)                      │
├─────────────────────────────────────────────────────────────────────┤
│                         API LAYER                                  │
│  Routes │ Request Validation │ Response Serialization │ Auth       │
├─────────────────────────────────────────────────────────────────────┤
│                    ORCHESTRATION LAYER (LangGraph)                  │
│  Parse → Compile → Validate → Deploy → Validate → Analyze         │
├────────────┬──────────────┬───────────────┬────────────────────────┤
│  PARSER    │  COMPILER    │  DEPLOYER     │  VALIDATOR             │
│  NL→Intent │  Intent→Topo │  Topo→EVE-NG  │  Post-deploy checks   │
├────────────┼──────────────┼───────────────┼────────────────────────┤
│  LLM       │  PROTOCOL    │  EVE-NG       │  DRIVER                │
│  LAYER     │  MODULES     │  CLIENT       │  LAYER                 │
│  ─────     │  ─────────   │  ──────────   │  ──────                │
│  Claude    │  OSPF        │  Lab CRUD     │  Cisco IOS/XE/XR/NXOS  │
│  OpenAI    │  EIGRP       │  Node CRUD    │  Juniper JunOS         │
│  Ollama    │  BGP         │  Link CRUD    │  Arista EOS            │
│            │  Static      │  Config Push  │  Nokia SR OS           │
│            │              │  Lifecycle    │  FRRouting             │
├────────────┴──────────────┼───────────────┼────────────────────────┤
│         IPAM ENGINE       │  RENDERER     │  ROLLBACK              │
│  Loopback allocation      │  Jinja2       │  Checkpoint/Restore    │
│  P2P subnet allocation    │  Per-vendor   │  Lab deletion          │
│  Area addressing          │  Templates    │                        │
├───────────────────────────┴───────────────┴────────────────────────┤
│                       PERSISTENCE LAYER                            │
│  SQLAlchemy + PostgreSQL │ Deployment History │ Templates          │
├────────────────────────────────────────────────────────────────────┤
│                    REPORTING & VISUALIZATION                       │
│  HTML/JSON Reports │ Graphviz │ Mermaid │ NetworkX                 │
└────────────────────────────────────────────────────────────────────┘
```

## Core Design Principles

### 1. LLM Boundary Separation
The LLM ONLY converts natural language → TopologyIntent (a Pydantic model).
It NEVER generates configs, addresses, or vendor-specific output. Everything
downstream is deterministic.

### 2. Vendor Independence
The orchestration layer has zero vendor-specific logic. All vendor knowledge
is encapsulated in drivers. Adding a new vendor = adding one driver file and
registering it.

### 3. Plugin Architecture
- **LLM Providers**: Pluggable via LLMProviderFactory
- **Vendor Drivers**: Pluggable via DriverRegistry
- **Protocol Modules**: Pluggable via ProtocolRegistry
- **Config Renderers**: Driver-based or Jinja2 template-based

### 4. Deterministic Deployment
Same TopologyIntent + same IPAM state = identical output. The IPAM engine
uses sequential allocation (not hashing) for predictable results.

## Data Flow

```
User Request (natural language)
    │
    ▼
┌─────────────┐
│  NL Parser  │ ← LLM Provider (Claude/OpenAI/Ollama)
│             │
│  Produces:  │
│  TopologyIntent (Pydantic model)
│  - NodeIntent[]
│  - LinkIntent[]
│  - ProtocolIntent[]
│  - RedistributionIntent[]
└──────┬──────┘
       │
       ▼
┌──────────────────┐
│ Topology Compiler │
│                  │
│  1. Create Nodes │ ← IPAM: allocate loopbacks
│  2. Create Links │ ← IPAM: allocate P2P subnets
│  3. Assign IPs   │ ← Driver: interface naming
│  4. Compile Proto│ ← Protocol Modules: OSPF/EIGRP/BGP/Static
│  5. Render Config│ ← Driver: vendor-specific config
│  6. Positions    │
│                  │
│  Produces:       │
│  Topology (fully resolved, vendor-neutral)
└──────┬───────────┘
       │
       ▼
┌──────────────┐
│   Deployer   │
│              │
│  1. Create Lab          ← EVE-NG API
│  2. Create Nodes        ← EVE-NG API
│  3. Create Links        ← EVE-NG API
│  4. Push Startup Config ← EVE-NG API
│  5. Start Nodes         ← EVE-NG API
│  6. Wait Convergence    │
│              │
│  Checkpoints for rollback at each stage
└──────┬───────┘
       │
       ▼
┌──────────────────┐
│ Validation Engine│
│                  │
│  Per-node:       │
│  - Interface up? │ ← Netmiko: show ip interface brief
│  - OSPF neighbor?│ ← Netmiko: show ip ospf neighbor
│  - EIGRP adj?   │ ← Netmiko: show ip eigrp neighbors
│  - BGP session? │ ← Netmiko: show ip bgp summary
│  - Routes?      │ ← Netmiko: show ip route
│                  │
│  Produces:       │
│  ValidationResult[]
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Failure Analysis │ ← LLM: analyze failures + suggest remediation
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ Report Generator │
│  - HTML report   │
│  - JSON report   │
│  - Topology diagram
└──────────────────┘
```

## LangGraph Workflow

```
parse_intent → compile_topology → validate_schema → deploy_topology
                                                         │
                                              ┌──────────┼──────────┐
                                              │          │          │
                                          (success)   (fail)   (dry_run)
                                              │          │          │
                                              ▼          ▼          ▼
                                    validate_deployment  END       END
                                              │
                                     ┌────────┼────────┐
                                     │                 │
                                 (failures)        (all pass)
                                     │                 │
                                     ▼                 ▼
                              analyze_failures        END
                                     │
                                     ▼
                                    END
```

## API Specification

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/topology` | Create topology from NL prompt |
| GET | `/api/v1/topology/{id}` | Get deployment status |
| GET | `/api/v1/topology/{id}/validation` | Get validation report |
| GET | `/api/v1/topology/{id}/schema` | Get topology schema |
| POST | `/api/v1/topology/{id}/rollback` | Rollback deployment |
| GET | `/api/v1/health` | Health check |
| GET | `/api/v1/vendors` | List supported vendors |
| GET | `/api/v1/protocols` | List supported protocols |
| GET | `/api/v1/labs` | List EVE-NG labs |

### Example Request

```bash
curl -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 4 OSPF routers in separate areas connected through area 0 with EIGRP redistribution",
    "vendor": "cisco_ios",
    "dry_run": false,
    "validate": true
  }'
```

## Directory Structure

```
projecteveng/
├── src/eveng_compiler/
│   ├── __init__.py              # Package version
│   ├── config.py                # Settings (pydantic-settings)
│   ├── main.py                  # FastAPI application
│   ├── models/                  # Pydantic data models
│   │   ├── topology.py          # Topology, Node, Link, Intent
│   │   ├── protocols.py         # OSPF/EIGRP/BGP/Static configs
│   │   ├── deployment.py        # Deployment state, validation
│   │   ├── vendor.py            # VendorPlatform enum
│   │   └── api.py               # Request/response models
│   ├── llm/                     # LLM abstraction layer
│   │   ├── base.py              # LLMProvider ABC
│   │   ├── claude_provider.py   # Anthropic implementation
│   │   ├── openai_provider.py   # OpenAI implementation
│   │   ├── ollama_provider.py   # Ollama implementation
│   │   └── factory.py           # Provider factory
│   ├── parser/                  # NL → TopologyIntent
│   │   └── nl_parser.py
│   ├── compiler/                # Intent → Topology
│   │   └── topology_compiler.py
│   ├── drivers/                 # Vendor-specific drivers
│   │   ├── base.py              # VendorDriver ABC + Registry
│   │   ├── cisco_ios.py
│   │   ├── cisco_iosxe.py
│   │   ├── cisco_iosxr.py
│   │   ├── cisco_nxos.py
│   │   ├── juniper_junos.py
│   │   ├── arista_eos.py
│   │   ├── nokia_sros.py
│   │   └── frrouting.py
│   ├── protocols/               # Protocol compilation modules
│   │   ├── base.py              # ProtocolModule ABC
│   │   ├── ospf.py
│   │   ├── eigrp.py
│   │   ├── bgp.py
│   │   ├── static.py
│   │   └── registry.py
│   ├── ipam/                    # Address management
│   │   └── engine.py
│   ├── eveng/                   # EVE-NG REST API client
│   │   └── client.py
│   ├── deployer/                # Deployment engine
│   │   └── deployer.py
│   ├── validator/               # Post-deployment validation
│   │   └── validator.py
│   ├── rollback/                # Rollback management
│   │   └── manager.py
│   ├── orchestrator/            # LangGraph workflow
│   │   ├── graph.py
│   │   ├── nodes.py
│   │   └── state.py
│   ├── renderer/                # Jinja2 config renderer
│   │   └── jinja_renderer.py
│   ├── templates/               # Jinja2 templates per vendor
│   │   └── cisco_ios/
│   ├── visualization/           # Graphviz/Mermaid/NetworkX
│   │   └── generator.py
│   ├── reporting/               # HTML/JSON report generation
│   │   └── generator.py
│   ├── persistence/             # SQLAlchemy database layer
│   │   └── database.py
│   └── api/                     # FastAPI routes
│       ├── routes.py
│       └── dependencies.py
├── tests/
│   ├── unit/
│   └── integration/
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
├── pyproject.toml
└── .env.example
```

## Security Considerations

1. **API Keys**: Stored as SecretStr in pydantic-settings, loaded from env vars
2. **EVE-NG Credentials**: Never logged, passed via SecretStr
3. **LLM Isolation**: LLM only produces structured intent, never executable code
4. **Input Validation**: All API inputs validated via Pydantic models
5. **CORS**: Configurable origins, defaults to restrictive in production
6. **No Shell Injection**: Config rendering uses f-strings, not shell commands

## Protocol Support Roadmap

| Phase | Protocols | Status |
|-------|-----------|--------|
| 1 | OSPF, EIGRP, BGP, Static | ✅ Implemented |
| 2 | MPLS, LDP, RSVP, SR, VRF, MP-BGP | Planned |
| 3 | EVPN, VXLAN, ISIS, Multicast | Planned |

## Adding a New Vendor

1. Create `src/eveng_compiler/drivers/new_vendor.py`
2. Implement `VendorDriver` abstract class
3. Add to `VendorPlatform` enum in `models/vendor.py`
4. Import in `drivers/base.py:register_all_drivers()`
5. Optionally add Jinja2 templates in `templates/new_vendor/`

## Adding a New Protocol

1. Create `src/eveng_compiler/protocols/new_protocol.py`
2. Implement `ProtocolModule` abstract class
3. Add to `ProtocolType` enum in `models/protocols.py`
4. Add config model to `models/protocols.py`
5. Register in `protocols/registry.py:register_all_protocols()`
6. Add rendering logic to each vendor driver
