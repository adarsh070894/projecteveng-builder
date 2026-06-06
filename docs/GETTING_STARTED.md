# EVE-NG Topology Compiler — Getting Started Guide

A complete step-by-step guide for beginners to install, configure, and use the
EVE-NG Topology Compiler on macOS and Windows.

---

## What This Tool Does

You type a sentence like:

> "Create 3 routers running OSPF in area 0 connected in a triangle"

And the system automatically:

1. Understands your request using a local AI (Ollama)
2. Designs the topology (nodes, links, IPs, subnets)
3. Generates complete router configurations (OSPF, BGP, EIGRP, etc.)
4. Creates the lab in EVE-NG
5. Creates all routers
6. Wires all connections
7. Pushes startup configs
8. Starts all routers

No manual work. No clicking in EVE-NG. No writing configs by hand.

---

## Prerequisites

| Component | Required |
|-----------|----------|
| EVE-NG server | Community or Pro, accessible over the network |
| Python 3.12+ | Installed on your Mac or Windows PC |
| Ollama | Free local AI — runs on your machine |
| Network access | Your PC must reach EVE-NG on port 80 or 443 |

Your PC runs the compiler. EVE-NG runs the lab. They communicate over REST API.

```
┌──────────────────┐         HTTP API          ┌──────────────┐
│  Your PC         │ ────────────────────────→  │  EVE-NG      │
│  (Mac/Windows)   │                            │  Server      │
│                  │                            │              │
│  - Compiler API  │                            │  - Labs      │
│  - Ollama (AI)   │                            │  - Nodes     │
│  - Python 3.12   │                            │  - Images    │
└──────────────────┘                            └──────────────┘
```

---

## macOS Installation

### Step 1 — Install Homebrew (if not already installed)

Open Terminal and run:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### Step 2 — Install Python 3.12

```bash
brew install python@3.12
```

Verify:

```bash
python3.12 --version
```

Should show `Python 3.12.x`.

### Step 3 — Install Ollama

Download from https://ollama.com/download/mac and install the app.

Or via terminal:

```bash
curl -fsSL https://ollama.com/install.sh | sudo sh
```

Then:

```bash
open /Applications/Ollama.app
ollama pull llama3
```

Wait for the download to complete (~4.7 GB).

### Step 4 — Clone or copy the project

```bash
cd ~
# If you have the project folder already, skip this.
# Otherwise copy the projecteveng folder to your home directory.
```

### Step 5 — Create virtual environment and install

```bash
cd ~/projecteveng
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev,all-llm]"
```

### Step 6 — Configure

```bash
cp .env.example .env
nano .env
```

Change these values:

```env
# EVE-NG Connection
ETC_EVENG_HOST=192.168.0.106    # ← Your EVE-NG server IP
ETC_EVENG_PORT=80               # ← Use 80 for HTTP, 443 for HTTPS
ETC_EVENG_USERNAME=admin        # ← Your EVE-NG username
ETC_EVENG_PASSWORD=eve          # ← Your EVE-NG password

# CML Connection (optional — only if you have CML)
ETC_CML_HOST=192.168.0.105      # ← Your CML server IP
ETC_CML_PORT=443
ETC_CML_USERNAME=admin
ETC_CML_PASSWORD=YourPassword

# LLM
ETC_LLM_PROVIDER=ollama
ETC_LLM_MODEL=llama3
```

Save and exit: `Ctrl+X`, then `Y`, then `Enter`.

### Step 7 — Start the compiler

Make sure Ollama is running (check the menu bar icon), then:

```bash
cd ~/projecteveng
source .venv/bin/activate
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080
```

You should see:

```
INFO  Starting EVE-NG Topology Compiler v1.0.0
INFO  LLM provider: ollama, model: llama3
INFO  EVE-NG host: 192.168.0.106:80
INFO  Uvicorn running on http://0.0.0.0:8080
```

### Step 8 — Verify

Open a **new terminal tab** and run:

```bash
curl -s http://localhost:8080/api/v1/health | python3 -m json.tool
```

You should see:

```json
{
    "status": "ok",
    "eveng_connected": true,
    "llm_available": true
}
```

If `eveng_connected` is `false`: check your EVE-NG IP and port in `.env`.
If `llm_available` is `false`: make sure Ollama is running (`open /Applications/Ollama.app`).

---

## Windows Installation

### Step 1 — Install Python 3.12

Download from https://www.python.org/downloads/

**Important:** Check "Add Python to PATH" during installation.

Verify in PowerShell:

```powershell
python --version
```

### Step 2 — Install Ollama

Download from https://ollama.com/download/windows and run the installer.

After installation, open PowerShell:

```powershell
ollama pull llama3
```

Wait for the download (~4.7 GB).

### Step 3 — Copy the project

Copy the `projecteveng` folder to your user directory (e.g., `C:\Users\YourName\projecteveng`).

### Step 4 — Create virtual environment and install

Open PowerShell:

```powershell
cd ~\projecteveng
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -e ".[dev,all-llm]"
```

If you get an execution policy error:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Then try the activate command again.

### Step 5 — Configure

```powershell
copy .env.example .env
notepad .env
```

Change these values:

```env
ETC_EVENG_HOST=192.168.0.106    # ← Your EVE-NG server IP
ETC_EVENG_PORT=80               # ← Use 80 for HTTP, 443 for HTTPS
ETC_EVENG_USERNAME=admin
ETC_EVENG_PASSWORD=eve

ETC_LLM_PROVIDER=ollama
ETC_LLM_MODEL=llama3
```

Save and close Notepad.

### Step 6 — Start the compiler

Make sure Ollama is running (check the system tray icon), then:

```powershell
cd ~\projecteveng
.\.venv\Scripts\Activate.ps1
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080
```

### Step 7 — Verify

Open a **new PowerShell window**:

```powershell
Invoke-RestMethod http://localhost:8080/api/v1/health | ConvertTo-Json
```

---

## Using the Tool

### Quick test (no EVE-NG needed)

Dry run tests the AI + compiler pipeline without touching EVE-NG:

**Mac:**
```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create 3 routers running OSPF in area 0 connected in a triangle", "vendor": "cisco_ios", "dry_run": true}' | python3 -m json.tool
```

**Windows PowerShell:**
```powershell
$body = @{
    prompt = "Create 3 routers running OSPF in area 0 connected in a triangle"
    vendor = "cisco_ios"
    dry_run = $true
} | ConvertTo-Json

Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### Deploy to EVE-NG

```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create 3 routers running OSPF in area 0 connected in a triangle", "vendor": "cisco_ios", "platform": "eveng", "dry_run": false}' | python3 -m json.tool
```

### Deploy to CML

```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create 3 routers running OSPF in area 0 connected in a triangle", "vendor": "cisco_ios", "platform": "cml", "dry_run": false}' | python3 -m json.tool
```

### Deploy VXLAN EVPN (NX-OS on CML)

```bash
curl -s -X POST http://localhost:8080/api/v1/topology -H "Content-Type: application/json" -d '{"prompt": "Create a VXLAN EVPN leaf-spine fabric with 2 spines and 3 leafs using Cisco NX-OS", "vendor": "cisco_nxos", "platform": "cml", "dry_run": false}' | python3 -m json.tool
```

**Windows PowerShell:**
```powershell
$body = @{
    prompt = "Create 3 routers running OSPF in area 0 connected in a triangle"
    vendor = "cisco_ios"
    dry_run = $false
} | ConvertTo-Json

Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology -Method POST -Body $body -ContentType "application/json" | ConvertTo-Json -Depth 10
```

### Use the Swagger UI (easiest for beginners)

Open your browser and go to:

```
http://localhost:8080/docs
```

Click **POST /api/v1/topology**, click **Try it out**, paste:

```json
{
    "prompt": "Create 3 routers running OSPF in area 0 connected in a triangle",
    "vendor": "cisco_ios",
    "dry_run": false
}
```

Click **Execute**.

---

## Example Prompts

| Prompt | What it creates |
|--------|-----------------|
| `Create 3 routers running OSPF in area 0 connected in a triangle` | 3 routers, OSPF area 0, triangle topology |
| `Create 4 OSPF routers in separate areas with EIGRP redistribution at the border router` | Multi-area OSPF + EIGRP + redistribution |
| `Create 3 BGP routers in AS 65001, 65002, 65003 full mesh` | eBGP full mesh, 3 autonomous systems |
| `Create a hub and spoke with R1 as hub, R2 R3 R4 as spokes, OSPF area 0` | Hub-spoke topology |
| `Create 2 routers with a static default route on R1 pointing to R2` | Static routing |
| `Create 5 routers in a ring topology running OSPF` | Ring topology |

---

## Supported Vendors

| Value | Platform | EIGRP Support |
|-------|----------|---------------|
| `cisco_ios` | Cisco IOS (default) | Yes |
| `cisco_iosxe` | Cisco IOS-XE | Yes |
| `cisco_iosxr` | Cisco IOS-XR | No |
| `cisco_nxos` | Cisco NX-OS | Yes |
| `juniper_junos` | Juniper JunOS | No |
| `arista_eos` | Arista EOS | No |
| `nokia_sros` | Nokia SR OS | No |
| `frrouting` | FRRouting | Yes |

**Note:** Your EVE-NG must have the corresponding image installed.
The default `cisco_ios` uses the `vios` template (Cisco vIOS Router).

---

## Check Deployment Status

Replace `<deployment_id>` with the ID from the deploy response:

**Mac:**
```bash
curl -s http://localhost:8080/api/v1/topology/<deployment_id> | python3 -m json.tool
```

**Windows:**
```powershell
Invoke-RestMethod http://localhost:8080/api/v1/topology/<deployment_id> | ConvertTo-Json -Depth 5
```

---

## Rollback (Delete Lab)

**Mac:**
```bash
curl -s -X POST http://localhost:8080/api/v1/topology/<deployment_id>/rollback -H "Content-Type: application/json" -d '{"deployment_id": "<deployment_id>"}' | python3 -m json.tool
```

**Windows:**
```powershell
$body = @{ deployment_id = "<deployment_id>" } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8080/api/v1/topology/<deployment_id>/rollback -Method POST -Body $body -ContentType "application/json"
```

---

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| GET | `/api/v1/health` | Check system health |
| POST | `/api/v1/topology` | Create topology from prompt |
| GET | `/api/v1/topology/{id}` | Check deployment status |
| GET | `/api/v1/topology/{id}/validation` | Validation report |
| GET | `/api/v1/topology/{id}/schema` | Get topology schema |
| POST | `/api/v1/topology/{id}/rollback` | Delete lab from EVE-NG |
| GET | `/api/v1/vendors` | List supported vendors |
| GET | `/api/v1/protocols` | List supported protocols |
| GET | `/api/v1/labs` | List EVE-NG labs |

---

## Everyday Usage (after setup)

Once everything is installed, your daily workflow is just:

### Mac

```bash
# Terminal 1 — Start the compiler
cd ~/projecteveng && source .venv/bin/activate
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080

# Terminal 2 — Send requests
curl -s -X POST http://localhost:8080/api/v1/topology \
  -H "Content-Type: application/json" \
  -d '{"prompt": "your topology description", "vendor": "cisco_ios", "dry_run": false}' \
  | python3 -m json.tool
```

### Windows

```powershell
# PowerShell 1 — Start the compiler
cd ~\projecteveng; .\.venv\Scripts\Activate.ps1
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080

# PowerShell 2 — Send requests (or use http://localhost:8080/docs in browser)
```

Ollama starts automatically on login (Mac menu bar / Windows system tray).

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `eveng_connected: false` | Check EVE-NG IP and port in `.env`. Use port 80 for HTTP, 443 for HTTPS |
| `llm_available: false` | Start Ollama: `open /Applications/Ollama.app` (Mac) or check system tray (Windows) |
| `Max nodes reached` | Delete unused labs in EVE-NG. Community edition has 128-node limit across ALL labs |
| `Failed to lock the lab` | On EVE-NG: `rm -f /opt/unetlab/labs/*.lock` and restart apache2 |
| Routers boot with no config | This is fixed — the compiler now sets config flags and wipes nodes before starting |
| Node creation fails | Check that the required image exists in EVE-NG (System > Manage Images) |
| Port 8080 already in use | Kill old server: `pkill -f "uvicorn eveng_compiler"` (Mac) or find/kill the process (Windows) |
| `pip install` fails | Make sure you're using Python 3.12+: `python3.12 --version` |
| Ollama slow on first request | Normal — first request loads the model into memory (~10 seconds). Subsequent requests are faster |

---

## EVE-NG Setup Notes

### Required Images

The compiler uses these EVE-NG templates by default:

| Vendor | Template | Image needed |
|--------|----------|-------------|
| Cisco IOS | `vios` | Cisco vIOS Router |
| Cisco IOS-XE | `csr1000vng` | Cisco CSR 1000V |
| Arista EOS | `veos` | Arista vEOS |

Upload images via EVE-NG web UI: **System > Manage Images**.

### Check Available Images

```bash
curl -s http://localhost:8080/api/v1/vendors | python3 -m json.tool
```

### EVE-NG Community vs Pro

| Feature | Community | Pro |
|---------|-----------|-----|
| Max nodes | 128 total | Unlimited |
| API access | Full | Full |
| Price | Free | Paid |

The compiler works with both editions.

---

## How It Works (Under the Hood)

```
"Create 3 OSPF routers in a triangle"
              │
              ▼
    ┌─── Ollama (llama3) ───┐
    │  Parses English into   │
    │  structured topology   │
    │  intent (JSON)         │
    └───────┬────────────────┘
            │
            ▼
    ┌─── Compiler ──────────┐
    │  Assigns:              │
    │  - Loopbacks           │
    │  - Interface IPs       │
    │  - OSPF areas          │
    │  - Subnet allocation   │
    └───────┬────────────────┘
            │
            ▼
    ┌─── Config Renderer ───┐
    │  Generates complete    │
    │  Cisco IOS configs:    │
    │  hostname, interfaces, │
    │  router ospf, etc.     │
    └───────┬────────────────┘
            │
            ▼
    ┌─── Deployer ──────────┐
    │  Calls EVE-NG API:     │
    │  1. Create lab         │
    │  2. Create nodes       │
    │  3. Create links       │
    │  4. Push configs       │
    │  5. Set config flags   │
    │  6. Wipe + start nodes │
    └────────────────────────┘
            │
            ▼
    EVE-NG lab running with
    configured routers
```

The AI only understands your request. Everything else (IPs, configs, deployment)
is deterministic — same request always produces the same result.
