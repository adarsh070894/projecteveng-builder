# EVE-NG Topology Compiler — Complete Capabilities Guide

Everything this platform can do, with exact commands and examples.
Supports deployment to both **EVE-NG** and **Cisco CML** from the same API.

---

## Table of Contents

1. [OSPF Topologies](#1-ospf-topologies)
2. [EIGRP Topologies](#2-eigrp-topologies)
3. [BGP Topologies](#3-bgp-topologies)
4. [Static Routing](#4-static-routing)
5. [Mixed Protocol / Redistribution](#5-mixed-protocol--redistribution)
6. [VXLAN EVPN Fabrics](#6-vxlan-evpn-fabrics)
7. [Multi-Vendor Topologies](#7-multi-vendor-topologies)
8. [Topology Shapes](#8-topology-shapes)
9. [Platform Selection (EVE-NG vs CML)](#9-platform-selection-eve-ng-vs-cml)
10. [Dry Run](#10-dry-run-test-without-deploying)
11. [Deployment Management](#11-deployment-management)
12. [Validation](#12-validation)
13. [Rollback](#13-rollback)
14. [Topology Schema Export](#14-topology-schema-export)
15. [System Information](#15-system-information)
16. [Swagger UI](#16-swagger-ui-browser)
17. [Automatic Features](#17-automatic-features)
18. [Supported Vendors](#18-supported-vendors)
19. [Supported Protocols](#19-supported-protocols)
20. [LLM Provider Switching](#20-llm-provider-switching)
21. [What Each Config Contains](#21-what-each-config-contains)
22. [Roadmap](#22-roadmap)

---

## 1. OSPF Topologies

### Basic OSPF — all routers in one area

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 routers running OSPF in area 0 connected in a triangle",
    "vendor": "cisco_ios",
    "platform": "eveng",
    "dry_run": false
  }' | python3 -m json.tool
```

### Multi-area OSPF

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 4 OSPF routers. R1 in area 1, R2 in area 2, R3 in area 3, R4 in area 0 as ABR connecting all areas",
    "vendor": "cisco_ios",
    "platform": "cml",
    "dry_run": false
  }' | python3 -m json.tool
```

### OSPF with stub areas

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 routers. R1 and R2 in OSPF area 0. R3 in OSPF stub area 1 connected to R2",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

### Large OSPF network

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 6 routers in a ring topology running OSPF area 0",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

---

## 2. EIGRP Topologies

### Basic EIGRP

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 routers running EIGRP AS 100 connected in a line R1-R2-R3",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

### EIGRP with custom AS

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 4 routers running EIGRP AS 200 in a hub and spoke with R1 as hub",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

**Note:** EIGRP only supported on Cisco IOS, IOS-XE, NX-OS, and FRRouting.

---

## 3. BGP Topologies

### eBGP full mesh

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 BGP routers. R1 in AS 65001, R2 in AS 65002, R3 in AS 65003. Full mesh eBGP between all",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

### iBGP with route reflector

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 4 routers in AS 65001. R1 is a route reflector. R2, R3, R4 are clients. All connected to R1",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

---

## 4. Static Routing

### Default route

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 2 routers connected together. R1 has a static default route pointing to R2",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

---

## 5. Mixed Protocol / Redistribution

### OSPF + EIGRP with mutual redistribution

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 4 OSPF routers in separate areas connected through area 0. Add a 5th router running EIGRP AS 100. Perform mutual redistribution at the border router between OSPF and EIGRP",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

### OSPF + BGP with redistribution

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 OSPF routers in area 0. R3 also runs eBGP with R4 in AS 65002. Redistribute BGP into OSPF on R3",
    "vendor": "cisco_ios",
    "dry_run": false
  }' | python3 -m json.tool
```

---

## 6. VXLAN EVPN Fabrics

### Arista VXLAN EVPN leaf-spine

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create a VXLAN EVPN leaf-spine fabric with 2 spine switches and 3 leaf switches using Arista EOS. eBGP between spines and leafs. BGP EVPN overlay for VXLAN.",
    "vendor": "arista_eos",
    "platform": "eveng",
    "dry_run": false
  }' | python3 -m json.tool
```

**What it creates on leaf switches:**
- `interface Vxlan1` with VTEP source, VNI mapping, udp-port 4789
- `vlan` with VNI name
- `router bgp` with `address-family evpn`
- `vlan` route-target with `rd auto` and `redistribute learned`

**What it creates on spine switches:**
- `router bgp` with `address-family evpn` forwarding routes
- `send-community extended` on all neighbors
- No VXLAN interfaces (spines don't do VTEP)

### Cisco NX-OS VXLAN EVPN (Nexus 9000)

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create a VXLAN EVPN leaf-spine fabric with 2 spine switches and 3 leaf switches using Cisco NX-OS Nexus 9000. eBGP between spines and leafs. BGP EVPN overlay for VXLAN.",
    "vendor": "cisco_nxos",
    "platform": "cml",
    "dry_run": false
  }' | python3 -m json.tool
```

**What it creates on NX-OS leaf switches:**
- `nv overlay evpn` + `feature nv overlay` + `feature vn-segment-vlan-based`
- `interface nve1` with host-reachability BGP, VNI, suppress-arp, ingress-replication
- `vlan` with `vn-segment` mapping
- `router bgp` with `address-family l2vpn evpn`, `send-community extended`
- `vni l2` with `rd auto` and `route-target import/export auto`

---

## 7. Multi-Vendor Topologies

### Cisco + Arista

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 routers running OSPF area 0. R1 is Cisco IOS, R2 is Arista EOS, R3 is Cisco IOS",
    "vendor": "cisco_ios",
    "dry_run": true
  }' | python3 -m json.tool
```

### Cisco + Juniper

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 2 routers running OSPF area 0. R1 is Cisco IOS, R2 is Juniper JunOS",
    "vendor": "cisco_ios",
    "dry_run": true
  }' | python3 -m json.tool
```

### FRRouting (free/open source)

```bash
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create 3 routers running OSPF area 0 in a triangle",
    "vendor": "frrouting",
    "dry_run": true
  }' | python3 -m json.tool
```

---

## 8. Topology Shapes

### Triangle
```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create 3 routers connected in a triangle running OSPF area 0", "vendor": "cisco_ios", "dry_run": false}' | python3 -m json.tool
```

### Line / Chain
```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create 4 routers in a line R1-R2-R3-R4 running OSPF area 0", "vendor": "cisco_ios", "dry_run": false}' | python3 -m json.tool
```

### Ring
```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create 5 routers in a ring topology running OSPF area 0", "vendor": "cisco_ios", "dry_run": false}' | python3 -m json.tool
```

### Hub and Spoke
```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create a hub and spoke topology with R1 as hub and R2 R3 R4 R5 as spokes running OSPF area 0", "vendor": "cisco_ios", "dry_run": false}' | python3 -m json.tool
```

### Full Mesh
```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create 4 routers in a full mesh topology running OSPF area 0", "vendor": "cisco_ios", "dry_run": false}' | python3 -m json.tool
```

### Leaf-Spine
```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create a leaf-spine fabric with 2 spines and 3 leafs using Arista EOS with VXLAN EVPN", "vendor": "arista_eos", "dry_run": false}' | python3 -m json.tool
```

---

## 9. Platform Selection (EVE-NG vs CML)

### Deploy to EVE-NG (default)

```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{
  "prompt": "Create 3 routers running OSPF area 0",
  "vendor": "cisco_ios",
  "platform": "eveng",
  "dry_run": false
}' | python3 -m json.tool
```

### Deploy to Cisco CML

```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{
  "prompt": "Create 3 routers running OSPF area 0",
  "vendor": "cisco_ios",
  "platform": "cml",
  "dry_run": false
}' | python3 -m json.tool
```

### Platform comparison

| Feature | EVE-NG | CML |
|---------|--------|-----|
| Deploy method | Node-by-node REST API | YAML import (single call) |
| Config push | Separate API call per node | Included in YAML import |
| Link model | Bridge networks | Direct interface-to-interface |
| Speed | ~1 second per node | Entire lab in 1 API call |
| Node limit | 128 (Community) | Based on license |
| Auth | Session cookies | JWT Bearer token |

### Available images per platform

**EVE-NG (192.168.0.106):**
| Template | Image |
|----------|-------|
| `vios` | Cisco vIOS Router 15.4 |
| `csr1000vng` | Cisco CSR 1000V IOS-XE 16.9 |
| `veos` | Arista vEOS 4.35.0F |

**CML (192.168.0.105):**
| Node Definition | Image |
|----------------|-------|
| `iosv` | IOSv 15.9(3) M10 |
| `csr1000v` | CSR1000v 17.03.08a |
| `iosxrv9000` | IOS XR 9000v 25.1.1 |
| `nxosv9000` | NX-OS 9300v 10.5.3.F |
| `cat8000v` | Cat 8000v 17.16.01a |
| `frr` | FRRouting 10.2.1 |
| `iol-xe` | IOL XE 17.16.01a |
| `ioll2-xe` | IOL L2 XE 17.16.01a |
| `iosvl2` | IOSv L2 2020 |
| `cat9000v-q200` | Cat 9000v Q200 17.15.03 |
| `cat9000v-uadp` | Cat 9000v UADP 17.15.03 |
| `alpine` | Alpine Linux 3.21.3 |
| `asav` | ASAv 9.23.1 |

---

## 10. Dry Run (Test Without Deploying)

```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{
  "prompt": "Create 3 routers running OSPF in area 0 connected in a triangle",
  "vendor": "cisco_ios",
  "dry_run": true
}' | python3 -m json.tool
```

Returns full topology schema with IPs, configs, and links — no EVE-NG or CML needed.

---

## 11. Deployment Management

### Check deployment status

```bash
curl -s http://localhost:8080/api/v1/topology/<deployment_id> | python3 -m json.tool
```

### List all EVE-NG labs

```bash
curl -s http://localhost:8080/api/v1/labs | python3 -m json.tool
```

---

## 12. Validation

### Get validation report

```bash
curl -s http://localhost:8080/api/v1/topology/<deployment_id>/validation | python3 -m json.tool
```

**Checks performed:** Interface IPs, interface status, OSPF/EIGRP/BGP neighbors, routes, BGP EVPN sessions.

---

## 13. Rollback

```bash
curl -s -X POST http://localhost:8080/api/v1/topology/<deployment_id>/rollback \
  -H "Content-Type: application/json" \
  -d '{"deployment_id": "<deployment_id>"}' | python3 -m json.tool
```

---

## 14. Topology Schema Export

```bash
curl -s http://localhost:8080/api/v1/topology/<deployment_id>/schema | python3 -m json.tool
```

---

## 15. System Information

```bash
# Health check
curl -s http://localhost:8080/api/v1/health | python3 -m json.tool

# Supported vendors
curl -s http://localhost:8080/api/v1/vendors | python3 -m json.tool

# Supported protocols
curl -s http://localhost:8080/api/v1/protocols | python3 -m json.tool
```

---

## 16. Swagger UI (Browser)

Open `http://localhost:8080/docs` — interactive API explorer, no curl needed.

---

## 17. Automatic Features

| Feature | How it works |
|---------|-------------|
| **IP addressing** | IPAM assigns loopbacks (10.255.0.x/32) and P2P subnets (10.0.0.x/30) |
| **Router ID** | Set to loopback IP |
| **Interface naming** | Correct per vendor (GigabitEthernet, Ethernet1/1, ge-0/0/0, etc.) |
| **OSPF network statements** | Generated with wildcard masks |
| **BGP neighbors** | Auto-detected from links with correct remote-AS |
| **Redistribution metrics** | Default EIGRP metric applied automatically |
| **VXLAN EVPN** | VNI, VTEP, NVE interface, BGP EVPN address family — all auto |
| **CML slot mapping** | NX-OS slot offset (mgmt0=slot0) handled automatically |
| **Config application** | EVE-NG: config flags + wipe. CML: YAML import with config |
| **Deterministic output** | Same prompt always produces the same topology |

---

## 18. Supported Vendors

| Vendor | `vendor` value | EVE-NG template | CML node def | EIGRP | EVPN/VXLAN |
|--------|---------------|-----------------|-------------|-------|------------|
| Cisco IOS | `cisco_ios` | vios | iosv | Yes | No |
| Cisco IOS-XE | `cisco_iosxe` | csr1000vng | csr1000v | Yes | No |
| Cisco IOS-XR | `cisco_iosxr` | xrv9k | iosxrv9000 | No | No |
| Cisco NX-OS | `cisco_nxos` | nxosv9k | nxosv9000 | Yes | **Yes** |
| Juniper JunOS | `juniper_junos` | vmx | — | No | No |
| Arista EOS | `arista_eos` | veos | — | No | **Yes** |
| Nokia SR OS | `nokia_sros` | sros | — | No | No |
| FRRouting | `frrouting` | linux | frr | Yes | No |

---

## 19. Supported Protocols

### Phase 1 (Implemented)

| Protocol | Features |
|----------|----------|
| **OSPF** | Single area, multi-area, stub, NSSA, ABR, redistribution, passive interfaces |
| **EIGRP** | AS number, network statements, redistribution |
| **BGP** | iBGP, eBGP, route-reflector, next-hop-self, update-source, address families |
| **Static** | Static routes, default routes, floating static |
| **EVPN/VXLAN** | Leaf-spine, VNI, VTEP, NVE, BGP EVPN address family (Arista + NX-OS) |

### Phase 2 (Planned)

MPLS, LDP, RSVP, Segment Routing, VRF, MP-BGP

### Phase 3 (Planned)

IS-IS, Multicast

---

## 20. LLM Provider Switching

Edit `~/projecteveng/.env`:

```env
# Ollama (local, free)
ETC_LLM_PROVIDER=ollama
ETC_LLM_MODEL=llama3

# Claude (best quality)
ETC_LLM_PROVIDER=claude
ETC_LLM_MODEL=claude-sonnet-4-20250514
ETC_ANTHROPIC_API_KEY=sk-ant-...

# OpenAI
ETC_LLM_PROVIDER=openai
ETC_LLM_MODEL=gpt-4o
ETC_OPENAI_API_KEY=sk-...
```

Restart the server after changing.

---

## 21. What Each Config Contains

### Cisco IOS/IOS-XE

```
hostname R1
interface Loopback0 / ip address / no shutdown
interface GigabitEthernet0/0 / ip address / no shutdown
router ospf 1 / router-id / network statements / wildcard masks
router eigrp / network / no auto-summary
router bgp / neighbor / address-family
ip route (static)
redistribute (between protocols)
```

### Cisco NX-OS (with VXLAN EVPN)

```
feature bgp / feature nv overlay / feature vn-segment-vlan-based
nv overlay evpn
interface nve1 / host-reachability protocol bgp / member vni
vlan X / vn-segment Y
router bgp / address-family l2vpn evpn / send-community extended
vni l2 / rd auto / route-target import/export auto
```

### Arista EOS (with VXLAN EVPN)

```
service routing protocols model multi-agent
interface Vxlan1 / vxlan source-interface / vxlan vlan X vni Y
router bgp / address-family evpn / neighbor activate
vlan X / rd auto / route-target both / redistribute learned
ip routing
```

### Juniper JunOS

```
set system host-name / set interfaces ge-0/0/0 unit 0 family inet address
set protocols ospf area 0.0.0.0 interface / set protocols bgp group
set routing-options static route / set routing-options autonomous-system
```

### FRRouting

```
frr version 8.5 / frr defaults traditional
interface eth0 / ip address
router ospf 1 / network / area
router bgp / neighbor / address-family
```

---

## 22. Roadmap

| Feature | Status |
|---------|--------|
| OSPF single/multi-area | ✅ Done |
| EIGRP | ✅ Done |
| BGP (iBGP/eBGP) | ✅ Done |
| Static routing | ✅ Done |
| Redistribution | ✅ Done |
| VXLAN EVPN (Arista EOS) | ✅ Done |
| VXLAN EVPN (Cisco NX-OS) | ✅ Done |
| 8 vendor drivers | ✅ Done |
| Automatic IP addressing | ✅ Done |
| EVE-NG deployment | ✅ Done |
| CML deployment | ✅ Done |
| Config push + auto-apply | ✅ Done |
| Dry run mode | ✅ Done |
| Rollback | ✅ Done |
| Validation engine | ✅ Done |
| Swagger UI | ✅ Done |
| HTML reports | ✅ Done |
| Topology diagrams | ✅ Done |
| Pluggable LLM | ✅ Done |
| MPLS/LDP/SR | 🔜 Phase 2 |
| VRF/MP-BGP | 🔜 Phase 2 |
| IS-IS | 🔜 Phase 3 |
| Web frontend (React) | 🔜 Future |
