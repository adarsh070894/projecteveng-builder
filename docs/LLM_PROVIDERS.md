# EVE-NG Topology Compiler — LLM Provider Guide

How to switch between AI providers. The compiler supports three LLM backends.
You can switch at any time by editing `.env` and restarting the server.

---

## Quick Reference

| Provider | Cost | Speed | Quality | Offline |
|----------|------|-------|---------|---------|
| Ollama (llama3) | Free | Medium | Good | Yes |
| Claude (Anthropic) | Paid | Fast | Best | No |
| OpenAI (GPT-4o) | Paid | Fast | Best | No |

---

## Provider 1 — Ollama (Local, Free)

Runs entirely on your machine. No internet needed. No API key needed.

### Setup

```bash
# Install (Mac)
open /Applications/Ollama.app
# or: curl -fsSL https://ollama.com/install.sh | sudo sh

# Install (Windows)
# Download from https://ollama.com/download/windows

# Pull a model
ollama pull llama3
```

### Configuration (`.env`)

```env
ETC_LLM_PROVIDER=ollama
ETC_LLM_MODEL=llama3
ETC_OLLAMA_BASE_URL=http://localhost:11434
```

### Available Ollama Models

| Model | Size | Pull command | Best for |
|-------|------|-------------|----------|
| `llama3` | 4.7 GB | `ollama pull llama3` | Default, good balance |
| `llama3.1` | 4.7 GB | `ollama pull llama3.1` | Slightly improved |
| `llama3.1:70b` | 40 GB | `ollama pull llama3.1:70b` | Best local quality (needs 64GB+ RAM) |
| `mistral` | 4.1 GB | `ollama pull mistral` | Fast, good for simple topologies |
| `codellama` | 3.8 GB | `ollama pull codellama` | Good with structured output |
| `qwen2` | 4.4 GB | `ollama pull qwen2` | Good multilingual support |
| `gemma2` | 5.4 GB | `ollama pull gemma2` | Google's model |
| `deepseek-coder-v2` | 8.9 GB | `ollama pull deepseek-coder-v2` | Strong with JSON/structured |
| `phi3` | 2.3 GB | `ollama pull phi3` | Smallest, fastest |

### Switch Ollama model

Just change the model name in `.env`:

```env
ETC_LLM_MODEL=mistral
```

Pull it first:

```bash
ollama pull mistral
```

Restart the server.

### Check what models you have

```bash
ollama list
```

### Ollama tips

- First request is slow (~10s) because the model loads into memory
- Subsequent requests are fast (~3-5s)
- Ollama runs in the background (menu bar icon on Mac, system tray on Windows)
- To free memory: `ollama stop llama3`
- RAM usage: ~4-5 GB for 8B models, ~40 GB for 70B models

---

## Provider 2 — Claude (Anthropic)

Best quality for complex topologies. Requires API key and internet.

### Get an API key

1. Go to https://console.anthropic.com
2. Sign up / log in
3. Go to API Keys
4. Create a new key
5. Copy the key (starts with `sk-ant-`)

### Configuration (`.env`)

```env
ETC_LLM_PROVIDER=claude
ETC_LLM_MODEL=claude-sonnet-4-20250514
ETC_ANTHROPIC_API_KEY=sk-ant-your-key-here
```

### Available Claude models

| Model | Speed | Quality | Cost |
|-------|-------|---------|------|
| `claude-sonnet-4-20250514` | Fast | Excellent | $3/$15 per MTok |
| `claude-opus-4-20250514` | Slower | Best | $15/$75 per MTok |
| `claude-haiku-3-5-20241022` | Fastest | Good | $0.80/$4 per MTok |

### Recommended

Use `claude-sonnet-4-20250514` — best balance of speed, quality, and cost for topology parsing.

---

## Provider 3 — OpenAI (GPT-4o)

Strong alternative. Requires API key and internet.

### Get an API key

1. Go to https://platform.openai.com
2. Sign up / log in
3. Go to API Keys
4. Create a new key
5. Copy the key (starts with `sk-`)

### Configuration (`.env`)

```env
ETC_LLM_PROVIDER=openai
ETC_LLM_MODEL=gpt-4o
ETC_OPENAI_API_KEY=sk-your-key-here
```

### Available OpenAI models

| Model | Speed | Quality | Cost |
|-------|-------|---------|------|
| `gpt-4o` | Fast | Excellent | $2.50/$10 per MTok |
| `gpt-4o-mini` | Fastest | Good | $0.15/$0.60 per MTok |
| `gpt-4-turbo` | Medium | Excellent | $10/$30 per MTok |

### Recommended

Use `gpt-4o` — best balance for topology parsing.

---

## How to Switch

### Step 1 — Edit `.env`

**Mac:**
```bash
nano ~/projecteveng/.env
```

**Windows:**
```powershell
notepad ~\projecteveng\.env
```

Change the three provider lines:

```env
ETC_LLM_PROVIDER=claude                    # or: ollama, openai
ETC_LLM_MODEL=claude-sonnet-4-20250514     # model name for chosen provider
ETC_ANTHROPIC_API_KEY=sk-ant-xxx           # only needed for claude
```

### Step 2 — Restart the server

**Mac:**
```bash
pkill -f "uvicorn eveng_compiler"
cd ~/projecteveng && source .venv/bin/activate
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080
```

**Windows:**
```powershell
# Close the PowerShell running the server, then:
cd ~\projecteveng
.\.venv\Scripts\Activate.ps1
uvicorn eveng_compiler.main:app --host 0.0.0.0 --port 8080
```

### Step 3 — Verify

```bash
curl -s http://localhost:8080/api/v1/health | python3 -m json.tool
```

Check that `llm_available` is `true`.

---

## Comparison

### When to use Ollama
- You want free, no API costs
- You're offline or in an air-gapped environment
- Privacy — your prompts never leave your machine
- You have enough RAM (8 GB minimum, 16 GB recommended)

### When to use Claude
- You want the best parsing accuracy
- Complex prompts with many routers and protocols
- You need consistent structured JSON output
- You have an Anthropic API key

### When to use OpenAI
- You already have an OpenAI API key
- You want cloud-hosted reliability
- Good balance of cost and quality

---

## Advanced: Temperature Setting

Controls how creative/random the AI responses are.

In `.env`:
```env
ETC_LLM_TEMPERATURE=0.1
```

| Value | Behavior |
|-------|----------|
| `0.0` | Most deterministic — same prompt always gives same result |
| `0.1` | Default — very consistent with slight variation |
| `0.5` | More creative — might interpret ambiguous prompts differently |
| `1.0` | Most random — not recommended for topology generation |

**Recommendation:** Keep at `0.1` for reliable topology parsing.

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `llm_available: false` (Ollama) | Start Ollama: `open /Applications/Ollama.app` or check system tray |
| `llm_available: false` (Claude) | Check API key in `.env`, verify at https://console.anthropic.com |
| `llm_available: false` (OpenAI) | Check API key in `.env`, verify at https://platform.openai.com |
| Ollama slow first request | Normal — model loading takes ~10s. Subsequent requests are faster |
| Claude/OpenAI errors | Check internet connection. Check API key hasn't expired. Check billing |
| Bad topology output | Try a different model. Claude Sonnet gives best results |
| `Parse error` in response | The LLM couldn't understand your prompt. Rephrase more clearly |
| Model not found (Ollama) | Run `ollama pull <model_name>` first |
