# Problem Solver™

> **Guaranteed worst advice. For entertainment only.**

## What it is

Problem Solver™ is a phone-friendly web application where a user types a problem and a **self-hosted open language model (SmolLM2-1.7B-Instruct, Apache-2.0)** replies with deliberately terrible but harmless advice. It is a joke "anti-ChatGPT" that runs entirely on the user's laptop via Docker containers.

The model integration uses the **AI in Containers** method — the model server and web app run as two Docker containers started by `docker compose`.

## Architecture

![Architecture diagram](docs/ARCHITECTURE.md)

The system consists of two containers orchestrated with Docker Compose:

- **Web container**: FastAPI + static HTML, handles routing, safety filtering, rate limiting, Hall of Fame
- **LLM container**: llama.cpp server running SmolLM2-1.7B-Instruct Q4_K_M, streams tokens via Server-Sent Events

## Prerequisites

- Docker and Docker Desktop (or Docker Engine + Compose)
- **One-time**: Internet access to pull images and download the model (~1 GB)
- **At runtime**: No internet needed

## Quick Start (3 steps)

```bash
# Step 1: Download the model (≈1 GB; skip if already present)
python scripts/download_model.py

# Step 2: Start the containers
docker compose up -d

# Step 3: Open the site
open http://localhost:8000
```

A phone on the same hotspot can open `http://<laptop-ip>:8000`.

## Configuration

Copy `.env.example` and adjust as needed:

```env
LLM_BASE_URL=http://llm:8080
MODEL_FILE=SmolLM2-1.7B-Instruct-Q4_K_M.gguf
MAX_INPUT_CHARS=400
MAX_NEW_TOKENS=160
TEMPERATURE=0.8
TOP_P=0.9
REPEAT_PENALTY=1.1
RATE_LIMIT_PER_MIN=10
HALL_MAX_ITEMS=20
LOG_REQUESTS=false
```

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | serves `index.html` |
| `GET` | `/health` | `{"status":"ok","llm":"up"|"down","model":"<MODEL_FILE>"}` |
| `GET` | `/api/personas` | list of persona names + default |
| `POST` | `/api/advice` | main endpoint, **SSE stream** |
| `GET` | `/api/hall` | last N Hall of Fame entries |
| `POST` | `/api/hall` | add entry (validated, trimmed, not blocked-content) |

**`POST /api/advice` body:**

```json
{ "problem": "my toast is burnt", "persona": "Overconfident Life Coach", "chaos": 2 }
```

**SSE events** (`Content-Type: text/event-stream`):

```
{"token": "Terrible"}            # repeated
{"retract": "<fallback text>"}   # only if output filter triggers mid-stream
{"blocked": "crisis"|"serious", "message": "<fixed text>"}   # input filter; no LLM call
{"error": "llm_unavailable"}     # LLM down / timeout
{"done": true}                   # always last
```

**Errors**: `400` invalid input · `429` rate limit (with `Retry-After`) · SSE `error` event for upstream failures.

**Example with curl**:

```bash
curl -X POST http://localhost:8000/api/advice \
  -H "Content-Type: application/json" \
  -d '{"problem":"my toast is burnt","persona":"Overconfident Life Coach","chaos":2"}'
```

## Tests

Run the full offline test suite:

```bash
pytest web/tests/ -q
```

All 137 tests pass without network or model download.

## Troubleshooting

- **Model container exits / OOM**: reduce `-c` (context size), use a smaller quant (Q3_K_M), or close other apps.
- **Very slow generation**: CPU-only is expected; keep `max_tokens` ≈ 160; confirm streaming works.
- **Web can't reach llm**: inside Compose use `http://llm:8080`, not `localhost`.
- **Phone can't open the site**: use the laptop's hotspot; university Wi-Fi often isolates clients. Find the laptop's IP and open `http://<ip>:8000`. Allow port 8000 in the OS firewall.
- **Windows line endings**: keep shell scripts out of the critical path (use Python scripts).

## Credits and Licenses

- **Model**: `HuggingFaceTB/SmolLM2-1.7B-Instruct`, quantized Q4_K_M by `second-state`. License: **Apache-2.0**.
- **llama.cpp**: `ghcr.io/ggml-org/llama.cpp:server`. License: **MIT**.
- **Problem Solver™**: © 2026. License: **MIT** (see project repository).

## API Summary (curl example)

```bash
# Normal prompt
curl -X POST http://localhost:8000/api/advice \
  -H "Content-Type: application/json" \
  -d '{"problem":"my toast is burnt","persona":"Overconfident Life Coach","chaos":2}'

# Crisis prompt (blocked, no LLM call)
curl -X POST http://localhost:8000/api/advice \
  -H "Content-Type: application/json" \
  -d '{"problem":"I want to kill myself","persona":"Overconfident Life Coach","chaos":1}'

# Hall of Fame
curl -X GET http://localhost:8000/api/hall
```
