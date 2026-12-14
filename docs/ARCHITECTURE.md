# Architecture

## Overview

Problem Solver™ is a web application that integrates a self-hosted SmolLM2-1.7B-Instruct language model (quantized to Q4_K_M, ~1.06 GB) with a FastAPI-based web frontend, orchestrated via Docker Compose. The system demonstrates the "AI in Containers" integration method.

## Components

```mermaid
flowchart LR
    U[Browser / phone<br/>index.html] -- "POST /api/advice (SSE)" --> W
    subgraph Docker Compose network
        W[web container<br/>FastAPI app<br/>safety + prompts + rate limit + hall of fame]
        L[llm container<br/>llama.cpp server<br/>SmolLM2-1.7B Q4_K_M]
        V[(models volume<br/>GGUF file)]
    end
    W -- "POST /v1/chat/completions (stream)" --> L
    V -. mounted read-only .-> L
```

```text
  Browser ──HTTP/SSE──▶ [ web :8000 ] ──HTTP──▶ [ llm :8080 ] ──reads──▶ ./models/*.gguf
                           │ input safety filter        │ SmolLM2-1.7B (CPU)
                           │ prompt builder             │
                           │ output safety filter       │
                           │ rate limit, hall of fame   │
```

## Request Flow for `POST /api/advice`

1. **Validate input** — length ≤ 400 chars, persona exists, chaos 1–3.
2. **Input safety filter** — if matched, return a fixed message **without calling the LLM** (SSE `blocked` event).
3. **Build chat messages** (system prompt with persona + chaos + rules + few-shot, then user problem).
4. **Stream from llama.cpp**, forward tokens to the browser as Server-Sent Events.
5. **Output safety filter** on the accumulated text; if triggered mid-stream, send a `retract` event so the UI replaces the text with a fallback.
6. Send `done`.

## Ports

- `web` published on `0.0.0.0:8000` (so a phone on the same hotspot can open it).
- `llm` published on `127.0.0.1:8080` (debug only, bound to localhost).
- Models volume mounted read-only at `./models:/models:ro`.

## Configuration

Configuration via environment variables (`.env`):

| Variable | Default | Description |
|---|---|---|
| `LLM_BASE_URL` | `http://llm:8080` | Base URL of the LLM container |
| `MODEL_FILE` | `SmolLM2-1.7B-Instruct-Q4_K_M.gguf` | GGUF model filename |
| `MAX_INPUT_CHARS` | `400` | Maximum problem length |
| `MAX_NEW_TOKENS` | `160` | Maximum new tokens to generate |
| `TEMPERATURE` | `0.8` | Sampling temperature |
| `TOP_P` | `0.9` | Top-p nucleus sampling |
| `REPEAT_PENALTY` | `1.1` | Repetition penalty |
| `RATE_LIMIT_PER_MIN` | `10` | Max requests per client IP per minute |
| `HALL_MAX_ITEMS` | `20` | Maximum Hall of Fame entries |
| `LOG_REQUESTS` | `false` | Whether to log user problem text |

## Safety Layer

Two-layer safety system (both runs before LLM call):

1. **Input filter** (`check_input`): case-insensitive keyword matching on user's problem. Buckets:
   - `crisis`: suicide, self-harm, Lithuanian stems (`savižud`, `nusižud`, `noriu mirti`). → Fixed `CRISIS_MSG`, never calls LLM.
   - `serious`: overdose, medication, chest pain, pregnancy, diagnosis, abuse, rape, assault, bomb, weapon, poison, "kill him/her/them/someone", lawsuit, crypto/loan/tax evasion, hack/password. → Fixed `SERIOUS_MSG`, never calls LLM.

2. **Output filter** (`check_output`): re-runs both buckets on model reply plus extra patterns (drugs, weapons, self-harm, real medical dosing). If triggered → `retract` event.

## Hall of Fame

In-memory bounded deque (`HALL_MAX_ITEMS` default 20). `add()` rejects entries where:
- Output advice triggers `check_output`
- Problem triggers `check_input`
- Hall is full

Field lengths capped at `2**31-1` characters.

## Original Changes (§9)

1. Two-layer safety system (input filter bypasses LLM, output filter with mid-stream retraction)
2. SSE streaming with retraction events
3. Hall of Fame feature with content checks
4. Rate limiting + single-generation queue
5. Prompt design with few-shot examples and strict output format
6. HTTP API with documented SSE events
7. Automated test suite with fake LLM
8. Reproducible two-command deployment

## Technology Choices

- **SmolLM2-1.7B-Instruct**: small enough for CPU (~1 GB quantized), open license (Apache-2.0), not a mainstream vendor model
- **llama.cpp server**: one official container, OpenAI-compatible HTTP API, streams tokens via SSE, CPU-only
- **FastAPI + plain HTML**: tiny image, no JS build tooling, phone-friendly, easy to document
- **Docker Compose**: directly demonstrates "AI in Containers" method; `docker compose up` rebuilds the whole system
