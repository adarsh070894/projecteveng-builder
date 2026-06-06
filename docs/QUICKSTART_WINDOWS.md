# EVE-NG Topology Compiler — Windows Quick Start Guide

Step-by-step guide to install and run on Windows.

---

## Install (one time only)

### 1. Install Python 3.12+

Download from https://www.python.org/downloads/

**During install, check both boxes:**
- ✅ Add Python to PATH
- ✅ Install for all users

Verify in PowerShell:
```powershell
python --version
```

### 2. Install Ollama

Download from https://ollama.com/download/windows and run the installer.

Pull the AI model:
```powershell
ollama pull llama3
```

Wait for the ~4.7 GB download. Ollama auto-starts on Windows — no need to run `ollama serve`.

### 3. Copy the project

Copy the `projecteveng` folder to `C:\Users\YourUsername\projecteveng`.

### 4. Setup virtual environment

```powershell
cd ~\projecteveng
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -e ".[dev,all-llm]"
```

If you get an execution policy error on `Activate.ps1`:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### 5. Configure

```powershell
copy .env.example .env
notepad .env
```

Edit these lines in Notepad:

```env
# EVE-NG
ETC_EVENG_HOST=192.168.0.106
ETC_EVENG_PORT=80
ETC_EVENG_USERNAME=admin
ETC_EVENG_PASSWORD=eve

# CML (optional)
ETC_CML_HOST=192.168.0.105
ETC_CML_PORT=443
ETC_CML_USERNAME=admin
ETC_CML_PASSWORD=YourPassword

# LLM
ETC_LLM_PROVIDER=ollama
ETC_LLM_MODEL=llama3
```

Save and close Notepad.

---

## Start (every time)

### Open PowerShell and run:

```powershell
cd ~\projecteveng
.\.venv\Scripts\Activate.ps1
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080
```

You should see:
```
INFO  Starting EVE-NG Topology Compiler v1.0.0
INFO  Uvicorn running on http://0.0.0.0:8080
```

Keep this window open.

---

## Use

### Option 1 — Browser (easiest)

1. Open **http://localhost:8080/docs**
2. Click **POST /api/v1/topology**
3. Click **Try it out**
4. Replace the JSON with your prompt:

```json
{
  "prompt": "Create 3 routers running OSPF in area 0 connected in a triangle",
  "vendor": "cisco_ios",
  "platform": "eveng",
  "dry_run": false,
  "validate": false
}
```

5. Click **Execute**
6. Scroll down to see the result

### Option 2 — PowerShell

Open a **second PowerShell window** and run:

```powershell
$body = '{"prompt": "Create 3 routers running OSPF in area 0 connected in a triangle", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

---

## Example Prompts

Copy any of these into the `prompt` field:

### OSPF

```powershell
# Triangle
$body = '{"prompt": "Create 3 routers running OSPF in area 0 connected in a triangle", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10

# Multi-area
$body = '{"prompt": "Create 4 OSPF routers in separate areas connected through area 0", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10

# Ring
$body = '{"prompt": "Create 5 routers in a ring topology running OSPF area 0", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### EIGRP

```powershell
$body = '{"prompt": "Create 3 routers running EIGRP AS 100 connected in a line", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### BGP

```powershell
$body = '{"prompt": "Create 3 BGP routers in AS 65001 65002 65003 full mesh eBGP", "vendor": "cisco_ios", "platform": "cml", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### OSPF + EIGRP Redistribution

```powershell
$body = '{"prompt": "Create 4 OSPF routers in separate areas with EIGRP redistribution at the border router", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### VXLAN EVPN (Arista on EVE-NG)

```powershell
$body = '{"prompt": "Create VXLAN EVPN leaf-spine with 2 spines and 3 leafs using Arista EOS", "vendor": "arista_eos", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### VXLAN EVPN (NX-OS on CML)

```powershell
$body = '{"prompt": "Create VXLAN EVPN leaf-spine with 2 spines and 3 leafs using Cisco NX-OS Nexus 9000", "vendor": "cisco_nxos", "platform": "cml", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### Hub and Spoke

```powershell
$body = '{"prompt": "Create a hub and spoke with R1 as hub and R2 R3 R4 as spokes running OSPF area 0", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### Static Routing

```powershell
$body = '{"prompt": "Create 2 routers with a static default route on R1 pointing to R2", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false, "validate": false}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

---

## Platform Options

| Field | Value | Description |
|-------|-------|-------------|
| `platform` | `"eveng"` | Deploy to EVE-NG |
| `platform` | `"cml"` | Deploy to Cisco CML |
| `dry_run` | `true` | Test only — no deployment |
| `dry_run` | `false` | Deploy to the platform |

---

## Vendor Options

| `vendor` value | Platform | EVPN/VXLAN |
|---------------|----------|------------|
| `"cisco_ios"` | Cisco IOS | No |
| `"cisco_iosxe"` | Cisco IOS-XE (CSR) | No |
| `"cisco_iosxr"` | Cisco IOS-XR | No |
| `"cisco_nxos"` | Cisco NX-OS (Nexus) | Yes |
| `"arista_eos"` | Arista EOS | Yes |
| `"juniper_junos"` | Juniper JunOS | No |
| `"nokia_sros"` | Nokia SR OS | No |
| `"frrouting"` | FRRouting | No |

---

## Other Commands

### Health check
```powershell
Invoke-RestMethod http://localhost:8080/api/v1/health | ConvertTo-Json
```

### List vendors
```powershell
Invoke-RestMethod http://localhost:8080/api/v1/vendors | ConvertTo-Json -Depth 5
```

### List protocols
```powershell
Invoke-RestMethod http://localhost:8080/api/v1/protocols | ConvertTo-Json
```

### Check deployment status
```powershell
Invoke-RestMethod http://localhost:8080/api/v1/topology/<deployment_id> | ConvertTo-Json -Depth 5
```

### Rollback (delete lab)
```powershell
$body = '{"deployment_id": "<deployment_id>"}'
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology/<deployment_id>/rollback -Method POST -Body $body -ContentType "application/json"
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `uvicorn not recognized` | Activate venv first: `.\.venv\Scripts\Activate.ps1` |
| `Activate.ps1 cannot be loaded` | Run: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| `ollama serve` error "address in use" | Ollama is already running — this is fine, skip it |
| `eveng_connected: false` | Check EVE-NG IP in `.env`, make sure port is 80 not 443 |
| `llm_available: false` | Check Ollama is running in system tray |
| `Max nodes reached` on EVE-NG | Delete old labs in EVE-NG web UI. Community limit is 128 nodes |
| Slow first request | Normal — Ollama loads the model on first use (~10 seconds) |
| `pip install` fails | Make sure Python 3.12+ and venv is activated |
