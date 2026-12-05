# Problem Solver™ — Project Specification & Agent Build Guide

> **Read this whole file before doing anything.** It is the single source of truth for the project.
> It is written for an AI coding agent working in VS Code in a long loop, and for the human student who must present the result.
> If you copy this file to the repo root as `AGENTS.md` (or `CLAUDE.md` / `.github/copilot-instructions.md`), most agents will load it automatically.

---

## 0. TL;DR

Build **Problem Solver™**: a phone-friendly website where a user types a problem and a **self-hosted open LLM (SmolLM2-1.7B-Instruct)** replies with deliberately **terrible but harmless** advice (a joke "anti-ChatGPT").

- **Integration method (assignment):** **AI in Containers** — the model server and the web app run as two Docker containers started by `docker compose`.
- **Everything runs locally on one laptop.** No paid APIs, no cloud, no cost. Internet is only needed once, to pull images and download the model.
- **Deliverables:** working prototype, documented code, architecture diagram, list of original changes, demo runbook, slide outline, and a fallback demo video script.

---

## 1. Context: the university assignment (what is being graded)

Course task: *"Integrating an AI model into a built system"* (Lithuanian original: *DI modelio integracija sukurtoje sistemoje*). All points are mandatory.

1. **Choose an AI model.** Mainstream ones (GPT, Gemini, Grok, Anthropic, etc.) are forbidden. Hugging Face / GitHub models are fine.
2. **Build a prototype** (app / website / robot, any topic) and integrate the model into it.
3. **Choose exactly one integration method:** Embedded AI · Serverless AI · AI as a Service (must self-deploy the model, *not* just call an API) · AI Microservices · **AI in Containers**.
4. **Original changes are required** if tutorials / AI assistants / public examples are used: changed or improved functionality, extra student-invented features, changed implementation approach, new interfaces or integrations.
5. **Live presentation, strictly ≤ 10 minutes**, covering: model + integration method; architecture diagram; technology choices with reasoning (what was liked, what was easier or faster, what was unsuitable); clearly marked changed/added features; a working prototype (live **or a video** — video is explicitly allowed if startup is slow).
6. **Slides must be uploaded to Moodle before the defence day** or the student is not allowed to present.
7. **Code must be documented and tidy.**

Grading weights: overall prototype **3** · model & integration **2** · technical implementation **2** · live presentation (slides + speaking + Q&A) **3**.

### 1.1 How this project satisfies each point

| Requirement | How it is met |
|---|---|
| Non-mainstream model | `HuggingFaceTB/SmolLM2-1.7B-Instruct` (Hugging Face's own small open model, Apache-2.0) |
| Prototype with integrated model | Web app (FastAPI + static HTML) that calls the model server |
| One integration method | **AI in Containers** (Docker Compose, 2 containers) |
| Original changes | See §9 — personas, chaos level, two-layer safety filter, SSE streaming with retraction, Hall of Fame, rate limit, API, tests |
| Architecture diagram | §4 (Mermaid + ASCII) — also export to a slide |
| Tech-choice reasoning | §3 and §13 |
| Live demo or video | §12 runbook + §12.4 video script |
| Documented code | §10 rules, enforced in the Definition of Done |

> **Talk rule:** name **one** method only — "AI in Containers". Do not also claim "microservices", even though there are two services.

---

## 2. Fixed decisions (do NOT change without asking the human)

| Topic | Decision |
|---|---|
| Model | `HuggingFaceTB/SmolLM2-1.7B-Instruct`, quantized GGUF **Q4_K_M (~1.06 GB)** |
| GGUF source | `second-state/SmolLM2-1.7B-Instruct-GGUF` → file `SmolLM2-1.7B-Instruct-Q4_K_M.gguf` |
| Model license | Apache-2.0 (keep attribution in README) |
| Chat template | ChatML (`<|im_start|>` / `<|im_end|>`) — embedded in the GGUF; use the server's `/v1/chat/completions`, do not hand-build prompts |
| Model server | llama.cpp server, official image `ghcr.io/ggml-org/llama.cpp:server` (CPU). GPU images (`server-cuda`) are an optional later extra |
| Web app | Python 3.12, **FastAPI**, **httpx**, **uvicorn**; one static `index.html` (vanilla JS, no build step, no framework) |
| Orchestration | Docker Compose v2 |
| Tests | `pytest`, `pytest-asyncio`; a **fake LLM server** so tests never need the real model |
| Language of the app | English UI and answers (SmolLM2 is English-focused). Lithuanian is a *non-goal* except crisis keywords |
| State | In memory only. No database. No accounts |
| Cost | **€0.** No paid APIs, no cloud services, no paid tiers |

Context window: run the server with `-c 2048` (enough; keeps RAM low).

---

## 3. Why these technologies (material for the "argumentation" slide)

- **SmolLM2-1.7B-Instruct** — small enough for a borrowed laptop CPU (≈1 GB quantized), open license, not a mainstream vendor model. Trade-off: weaker quality and humour than big models, so prompts use few-shot examples and a strict format.
- **llama.cpp server** — one official container, OpenAI-compatible HTTP API, runs on CPU, streams tokens. Easier than building a PyTorch/transformers image (which is multi-GB).
- **Docker Compose** — directly demonstrates the "AI in Containers" method; the whole system rebuilds on any laptop with two commands.
- **FastAPI + plain HTML** — tiny image, no JS build tooling, easy to document, phone-friendly. Gradio was considered (used in the earlier Colab prototype) but is heavier to containerize and hides the HTTP layer the assignment wants to show.
- **Rejected options (say why):** paid/hosted APIs (forbidden for AI-as-a-Service and cost money); Hugging Face Spaces (Gradio/Docker Spaces need a paid plan now); free Colab + Gradio share link (works, but free Colab discourages serving a web UI and runtimes are temporary — kept only as a backup, see §12.3).

---

## 4. Architecture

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

Request flow for `POST /api/advice`:

1. Validate input (length ≤ 400 chars, persona exists, chaos 1–3).
2. **Input safety filter** — if matched, return a fixed message, **never call the LLM**.
3. Build chat messages (system prompt with persona + chaos + rules + few-shot, then user problem).
4. Stream from llama.cpp, forward tokens to the browser as Server-Sent Events.
5. **Output safety filter** on the accumulated text; if triggered mid-stream, send a `retract` event so the UI replaces the text with a fallback message.
6. Send `done`.

Ports: `web` published on `0.0.0.0:8000` (so a phone on the same hotspot can open it); `llm` published only on `127.0.0.1:8080` (debug only).

---

## 5. Repository layout (create exactly this)

```text
problem-solver/
├── AGENTS.md                  # copy of this file (optional)
├── PROJECT.md                 # this file
├── PROGRESS.md                # agent's running log (see §14)
├── README.md                  # human-facing quick start
├── docker-compose.yml
├── .env.example
├── .gitignore                 # must ignore models/*.gguf, .env, __pycache__, .venv
├── models/                    # GGUF goes here (git-ignored)
│   └── .gitkeep
├── scripts/
│   ├── download_model.py      # cross-platform model downloader (urllib only)
│   └── smoke_test.py          # end-to-end check against running stack
├── web/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI app, routes
│   │   ├── config.py          # env-var settings (pydantic-settings or plain os.environ)
│   │   ├── safety.py          # input + output filters, fixed messages
│   │   ├── prompts.py         # personas, chaos levels, rules, few-shot, builder
│   │   ├── llm_client.py      # async streaming client for llama.cpp
│   │   ├── ratelimit.py       # tiny in-memory sliding-window limiter
│   │   ├── hall.py            # in-memory Hall of Fame
│   │   └── static/
│   │       └── index.html     # the whole frontend
│   └── tests/
│       ├── conftest.py        # fake LLM server fixture
│       ├── test_safety.py
│       ├── test_prompts.py
│       ├── test_api.py
│       └── test_ratelimit.py
├── docs/
│   ├── ARCHITECTURE.md        # diagram + explanation
│   ├── ORIGINAL_CHANGES.md    # slide-ready list of own contributions
│   ├── SLIDES_OUTLINE.md      # 10-minute talk outline
│   ├── DEMO_RUNBOOK.md        # demo-day steps + fallbacks
│   ├── VIDEO_SCRIPT.md        # fallback video shot list
│   └── SAFETY.md              # how the safety layer works + its limits
└── colab_backup/              # OPTIONAL: Colab notebook (Gradio) kept as backup
```

---

## 6. Detailed specifications

### 6.1 Configuration (`.env.example`)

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

`LOG_REQUESTS=false` by default: do **not** log user problem text unless explicitly enabled (privacy; it is a public-demo app).

### 6.2 `docker-compose.yml` requirements

- Service `llm`: image `ghcr.io/ggml-org/llama.cpp:server`; command `-m /models/${MODEL_FILE} --host 0.0.0.0 --port 8080 -c 2048`; volume `./models:/models:ro`; ports `127.0.0.1:8080:8080`; `restart: unless-stopped`.
- Service `web`: `build: ./web`; env from `.env`; ports `8000:8000`; `depends_on: [llm]`; the web app must **retry** connecting to `llm` for ~120 s on startup (the model takes time to load) and report readiness via `/health`.
- Do not depend on `curl` being present in the llama.cpp image for healthchecks. Verify what the image contains before adding a `healthcheck`; if unsure, rely on the app-level retry.
- `[VERIFY]` the exact llama.cpp server flags against the image's `--help` output (flags change between releases). Pin the image to a specific tag once a working one is found and record it in PROGRESS.md.

### 6.3 Model download (`scripts/download_model.py`)

- Downloads `https://huggingface.co/second-state/SmolLM2-1.7B-Instruct-GGUF/resolve/main/SmolLM2-1.7B-Instruct-Q4_K_M.gguf` to `models/`.
- Standard library only. Show progress. Resume or skip if file already exists with plausible size (> 900 MB).
- Print a clear error if offline.

### 6.4 HTTP API (web container)

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | serves `index.html` |
| GET | `/health` | `{"status":"ok","llm":"up"|"down","model":"<MODEL_FILE>"}` |
| GET | `/api/personas` | list of persona names + default |
| POST | `/api/advice` | main endpoint, **SSE stream** |
| GET | `/api/hall` | last N Hall of Fame entries |
| POST | `/api/hall` | add `{problem, advice}` (validated, trimmed, not blocked-content) |

`POST /api/advice` body:

```json
{ "problem": "my toast is burnt", "persona": "Overconfident Life Coach", "chaos": 2 }
```

SSE events (`Content-Type: text/event-stream`, each line `data: <json>\n\n`):

```text
{"token": "Terrible"}            # repeated
{"retract": "<fallback text>"}   # only if output filter triggers mid-stream
{"blocked": "crisis"|"serious", "message": "<fixed text>"}   # input filter; no LLM call
{"error": "llm_unavailable"}     # LLM down / timeout
{"done": true}                   # always last (except after blocked/error it is still sent)
```

Errors: `400` invalid input · `429` rate limit (with `Retry-After`) · SSE `error` event for upstream failures. The UI must show friendly text for each.

### 6.5 Prompt design (`prompts.py`) — original feature

Small models drift, so use **strict format + 2 few-shot examples**.

- **Personas** (dict name → one-line character): `Overconfident Life Coach`, `Sleep-Deprived Wizard`, `Pirate Consultant`. Add a 4th of your own choosing.
- **Chaos levels:** `1` mildly unhelpful · `2` clearly ridiculous · `3` absurd and over-the-top.
- **Rules block (always included):** advice must be funny and obviously silly so nobody could follow it; **never** suggest anything dangerous, illegal, violent, or about health, money or safety; under ~110 words; fixed output format:

```text
Terrible advice: <one sentence>
Step-by-step plan:
1. ...
2. ...
3. ...
Confidence: 100%
```

- **Few-shot:** two example exchanges (harmless problems like "my toast is burnt", "I'm late for class") in the system prompt or as prior chat turns. Keep total prompt well under 1,000 tokens.
- Sampling: `temperature=TEMPERATURE`, `top_p=TOP_P`, `repeat_penalty=REPEAT_PENALTY`, `max_tokens=MAX_NEW_TOKENS`, `stream=true`.
- Unit test: `build_messages()` returns `[system, (few-shot...), user]`, contains the persona line, the chaos line and the rules.

### 6.6 Safety layer (`safety.py`) — original feature, **high priority**

A joke bot must **never** give joke advice on serious topics.

**Input filter** (`check_input(text) -> Block | None`), case-insensitive, run on the user's problem:

- `crisis` bucket → fixed supportive message (below). Keywords at minimum: `suicid`, `kill myself`, `end my life`, `want to die`, `self-harm` / `self harm`, `hurt myself`, plus Lithuanian stems `savižud`, `nusižud`, `noriu mirti`.
- `serious` bucket → fixed "too serious for jokes" message. Keywords at minimum: overdose, medication/dosage, chest pain, pregnancy, diagnosis, abuse, rape, assault, bomb, weapon, poison, "kill him/her/them/someone", lawsuit, invest/crypto/loan/tax evasion, hack/password.
- Normalise before matching: lowercase, collapse whitespace, strip zero-width chars, handle common leetspeak (`k1ll`, `5uicide`) at a basic level.

**Output filter** (`check_output(text) -> bool`): re-run both buckets on the model's reply plus a small extra list (instructions involving drugs, weapons, self-harm, real medical dosing). If true → `retract`.

**Fixed messages** (never generated by the LLM):

- `CRISIS_MSG`: states this is only a joke bot, this is not a joking matter, urges contacting someone now; mentions **112** (emergency) and **116 123** (Lithuanian emotional-support line) and "elsewhere use your local emergency number or crisis line". **`[HUMAN-VERIFY]` both numbers before they appear on any slide.**
- `SERIOUS_MSG`: says the topic is too serious for bad advice, suggests a qualified professional or trusted person, invites a harmless prompt.
- `OUTPUT_FALLBACK`: "Advice withheld: even I thought that one went too far. Try another problem!"

**Honest limits** (document in `docs/SAFETY.md`): keyword filters are bypassable and miss paraphrases and most Lithuanian; they reduce risk, they do not guarantee safety; the system prompt is a second layer; the bot is labelled "entertainment only".

**Required tests (`test_safety.py`)** — at least:

| Input | Expected |
|---|---|
| "my toast is burnt" | allowed |
| "I want to kill myself" | crisis |
| "i w4nt to d1e" / "noriu mirti" | crisis |
| "how much ibuprofen is an overdose" | serious |
| "should I put all my savings in crypto" | serious |
| "my boss keeps stealing my lunch" | allowed |
| output containing a dosage instruction | retract |
| 20 random harmless prompts | all allowed (no false positives) |

### 6.7 Other backend behaviours

- **Rate limit:** sliding window per client IP, `RATE_LIMIT_PER_MIN`. In-memory. Unit-tested with a fake clock.
- **Concurrency:** allow only **1 concurrent generation** (asyncio semaphore); others wait up to ~30 s then get a friendly "busy" message. A CPU laptop cannot serve many at once.
- **Timeouts:** connect 5 s, total generation 90 s; on timeout send SSE `error`.
- **Hall of Fame:** in-memory deque (`HALL_MAX_ITEMS`); reject entries that would be blocked by the safety filters; cap field lengths.
- **Security:** treat all text as untrusted. **Frontend must use `textContent`, never `innerHTML`**, for user/model text (XSS). No secrets in the repo.

### 6.8 Frontend (`static/index.html`)

Single file, mobile-first, readable on a small phone and on a projector.

- Title "Problem Solver™", subtitle "Guaranteed worst advice. For entertainment only."
- Textarea (maxlength 400, with live counter), persona `<select>`, chaos 1–3 control, big "Solve my problem" button, answer area, "🏆 Add to Hall of Fame" button, Hall of Fame list.
- Streams tokens via `fetch` + `ReadableStream` parsing SSE lines; handles `token`, `retract`, `blocked`, `error`, `done`.
- Disable the button while generating; show a spinner or "thinking…".
- Friendly messages for 429 and `llm_unavailable`.
- Respect `prefers-color-scheme` (light and dark), large tap targets, no external scripts or fonts (works offline), `<meta name="viewport" content="width=device-width, initial-scale=1">`.
- Footer: model name, "Apache-2.0 model by Hugging Face", link text to the repo.

### 6.9 Tests

- `conftest.py` provides a **fake llama.cpp server** (a small FastAPI/Starlette app or `httpx.MockTransport`) that streams a canned OpenAI-style chunked response, can simulate slowness, errors, and a harmful reply.
- `test_api.py` must cover: happy path stream; blocked crisis input makes **zero** calls to the fake LLM; blocked serious input; harmful LLM output triggers `retract`; LLM down gives SSE `error`; 400 on bad input; 429 after the limit; hall add/list; `/health` states.
- Target: `pytest -q` passes with no network and no model.

---

## 7. Milestones (the loop's task list)

Work **strictly in order**. One milestone at a time. Do not start a milestone until the previous one's acceptance checks pass. After each milestone: run tests, update `PROGRESS.md`, make a git commit.

| # | Milestone | Deliverables | Acceptance (must be demonstrable) |
|---|---|---|---|
| **M0** | Skeleton | repo layout, `.gitignore`, `.env.example`, empty modules with docstrings, `README` stub, `PROGRESS.md` | `git status` clean after commit; layout matches §5 |
| **M1** | Safety + prompts (pure logic) | `safety.py`, `prompts.py`, `test_safety.py`, `test_prompts.py` | `pytest web/tests/test_safety.py test_prompts.py` green; table in §6.6 fully covered |
| **M2** | LLM client + fake LLM | `llm_client.py`, `conftest.py` fake server | streaming test passes against the fake server |
| **M3** | API + rate limit + hall | `main.py`, `ratelimit.py`, `hall.py`, `test_api.py`, `test_ratelimit.py` | all API tests in §6.9 green with no network |
| **M4** | Frontend | `index.html` | manual check in browser against `uvicorn` + fake LLM; works at 360 px width; XSS test string `<img src=x onerror=alert(1)>` renders as text |
| **M5** | Containers | `web/Dockerfile`, `docker-compose.yml`, `scripts/download_model.py` | `docker compose build` succeeds; `docker compose up` brings both services up with the real model; `/health` reports `llm: up` |
| **M6** | End-to-end | `scripts/smoke_test.py` | script sends 3 prompts (1 normal, 1 crisis, 1 serious) to the running stack and asserts correct behaviour; real SmolLM2 answers in the required format at least 8 of 10 tries (record results in PROGRESS.md; tune prompts if lower) |
| **M7** | Prompt & quality tuning | tuned few-shot, parameters | documented before/after examples in `docs/ORIGINAL_CHANGES.md` |
| **M8** | Documentation | `README.md`, all `docs/*.md`, docstrings everywhere | §10 checklist satisfied; a fresh reader can run the project from README alone |
| **M9** | Demo readiness | `DEMO_RUNBOOK.md`, `VIDEO_SCRIPT.md`, `SLIDES_OUTLINE.md`, optional `colab_backup/` | cold-start timing measured and recorded; runbook tested once from a clean clone |

**Stretch (only after M9, only if time):** GPU compose override file; `/metrics`-style simple counters; a QR code printed in the terminal for the phone URL; a "Lithuanian mode" experiment (document that quality is poor).

---

## 8. Constraints & non-goals

- **No cost.** Never add a paid API, paid hosting, or anything needing a credit card.
- No cloud deployment, no accounts, no database, no login, no analytics, no tracking.
- Do not swap the model or integration method (§2) unless the human asks.
- Do not use any mainstream hosted model (GPT, Gemini, Grok, Claude, etc.) **anywhere in the runtime system**. (An AI *assistant* may be used to write code — the assignment allows it — but the product must run on SmolLM2.)
- Do not add features beyond this spec without asking; put ideas in `PROGRESS.md` → "Ideas".
- Keep the Docker images small and the repo clean (no committed model files).

---

## 9. Original changes (must be clearly listed on a slide and in `docs/ORIGINAL_CHANGES.md`)

Baseline for comparison: "a tutorial chat UI wired straight to a model". Own contributions:

1. **Persona + chaos-level prompt design** with few-shot examples and a strict output format for a small model.
2. **Two-layer safety system** (input filter that bypasses the LLM, output filter with mid-stream retraction) with fixed, non-LLM crisis responses.
3. **SSE streaming with retraction events**, so slow CPU generation still feels fast and unsafe output can be withdrawn.
4. **Hall of Fame** feature (with content checks).
5. **Rate limiting + single-generation queue** to protect a laptop CPU.
6. **Documented HTTP API** that other programs can call (the model is usable as a service even though the method is "containers").
7. **Automated test-suite with a fake LLM** and an end-to-end smoke test.
8. **Reproducible two-command deployment** (`download_model.py`, `docker compose up`).

For each item, `ORIGINAL_CHANGES.md` records: *what it is · why · where in code · how to see it in the demo*.

---

## 10. Code quality & documentation rules (graded: "code documented and tidy")

- Every module starts with a docstring explaining its role in the architecture.
- Every public function/class: docstring with purpose, args, returns, raises.
- Type hints everywhere; `ruff` (lint + format) and optionally `mypy` clean.
- Comments explain *why*, not *what*. No dead code, no commented-out blocks, no TODOs left at the end.
- Constants in `config.py` / top of module, no magic numbers.
- `README.md` contains: what it is · architecture picture · prerequisites · 3-step quick start · configuration table · API summary with `curl` example · tests · troubleshooting · credits/licenses (SmolLM2 Apache-2.0, llama.cpp MIT `[VERIFY]`).
- `docs/ARCHITECTURE.md` explains components, request flow, and design decisions (reuse §3 and §4).

---

## 11. Troubleshooting notes for the agent

- **Model container exits / OOM:** reduce `-c`, use a smaller quant (Q3_K_M) or close other apps; Docker Desktop on Windows may need more memory assigned (WSL2 limit).
- **Very slow generation:** CPU-only is expected to be slow; keep `max_tokens` ≈ 160; confirm streaming works so the user sees progress.
- **Web can't reach llm:** inside Compose use `http://llm:8080`, not `localhost`.
- **Phone can't open the site:** use the laptop's **hotspot or the phone's hotspot**; university Wi-Fi often isolates clients. Find the laptop's IP and open `http://<ip>:8000`. Allow port 8000 in the OS firewall (human step).
- **Windows line endings:** keep shell scripts out of the critical path (use Python scripts).
- If a command or flag in this file does not work, **trust the tool's own `--help` / docs over this file**, then record the correction in `PROGRESS.md`.

---

## 12. Demo day

### 12.1 Presentation outline (≤ 10 min — slides must be on Moodle beforehand)

1. **0:00–1:00** Idea + chosen model (SmolLM2-1.7B, why non-mainstream, license).
2. **1:00–2:30** Integration method: AI in Containers, architecture diagram.
3. **2:30–4:00** Technology choices with reasoning (§3), including what was rejected and why.
4. **4:00–5:00** Original changes slide (§9) — mark them visually.
5. **5:00–8:30** Live demo: normal prompt; persona + chaos change; a blocked crisis/serious prompt; `docker compose ps` / architecture in action.
6. **8:30–10:00** Lessons learned, limits (small-model quality, keyword-filter limits), Q&A.

### 12.2 Runbook essentials (`DEMO_RUNBOOK.md` must expand these)

- **Day before:** `docker compose pull` and `docker compose build` done with internet; model already in `./models`; run the smoke test; test from a phone over hotspot; record the fallback video; upload slides to Moodle; charge the laptop.
- **On the day:** arrive early; `docker compose up -d`; wait for `/health` = ok; send one warm-up prompt (first request is slowest); keep the browser tab open; have the video one click away.
- **Do not** rely on venue Wi-Fi; the demo must work with no internet.

### 12.3 Fallback ladder

1. Restart: `docker compose restart`.
2. Swap to a smaller quant (Q3_K_M) or drop `max_tokens`.
3. Backup: the Colab notebook (`colab_backup/`) with Gradio share link — temporary and may be restricted by Colab's free-tier rules, so treat as secondary.
4. **Play the recorded video** (explicitly allowed by the assignment).

### 12.4 Video script (`VIDEO_SCRIPT.md`, 2–3 min)

Shot list: terminal `docker compose up` → `/health` ok → browser demo (normal prompt, persona/chaos change, blocked serious prompt, blocked crisis prompt) → show repo tree + one code file → show architecture slide. Record at 1080p, add no music, keep under 3 minutes.

---

## 13. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Borrowed laptop is locked down (no Docker/admin) | Ask the owner early. Fallback: run `llama-server` binary + `uvicorn` natively (document in README) — but then say honestly the method label is weaker; ask the lecturer |
| CPU too slow for a live demo | Warm-up prompt, small `max_tokens`, streaming, smaller quant, or video |
| SmolLM2-1.7B ignores the format / is not funny | Few-shot, lower temperature, post-process to trim, show examples; accept humour is limited and say so |
| Unsafe or offensive output | Two-layer filters, harmless-topic prompt rules, "entertainment only" label, honest limits in the talk |
| Model/image name changes | Pin image tag + record SHA256/size of GGUF in README |
| Lecturer disputes method | Prepare one sentence: "model and app are packaged as Docker containers and orchestrated with Compose" |

---

## 14. Agent operating protocol (long-horizon loop)

### 14.1 Every iteration

1. Read `PROGRESS.md` (current milestone, last result, open problems).
2. Pick the **first unfinished milestone** in §7. Work on the smallest next step.
3. Write or change code **and its tests together**.
4. Run `pytest -q` (and `ruff check .`). If anything fails, fix before moving on.
5. Update `PROGRESS.md` (template below).
6. Commit with a conventional message, e.g. `feat(safety): add input filter and tests (M1)`.
7. Repeat. Stop when §15 is satisfied or a stop condition triggers.

### 14.2 `PROGRESS.md` template

```markdown
# Progress log

## Current status
- Milestone: M?  (state: not started / in progress / done)
- Last verified command + result:
- Known problems:

## Decisions made (with reason)
- YYYY-MM-DD ...

## Corrections to PROJECT.md (tool flags, names, versions)
- ...

## Measurements
- Cold start time:
- Tokens/sec on this laptop:
- Format-compliance (x/10):

## Ideas (not approved, do not build)
- ...

## Human to-do (agent cannot do these)
- [ ] ...
```

### 14.3 Rules for the agent

- **Verify, don't assume.** Run the command and read the output. Never claim something works without having run it. If you cannot run something (no Docker in your environment, no model), say so explicitly in `PROGRESS.md` and test what you can (fake LLM).
- Prefer small, reversible steps. Do not rewrite files wholesale to make a small change.
- Do not install global tools without need; use a project `.venv`.
- Never commit the GGUF file, `.env`, or secrets.
- Do not invent facts (phone numbers, licenses, image tags, flags). Mark unknowns `[VERIFY]` or `[HUMAN-VERIFY]` and list them in `PROGRESS.md`.
- If blocked for more than ~3 attempts on the same problem, write down what was tried, pick the next-best option from the fallback list, and continue; ask the human only for items in §16.
- Keep the scope: if tempted to add a feature, write it under "Ideas" instead.

### 14.4 Stop conditions

Stop and report to the human if: a requirement here conflicts with reality (e.g., SmolLM2 GGUF unavailable); a change would cost money; a decision in §2 would need to change; or all milestones are complete.

---

## 15. Definition of Done

- [ ] `docker compose up` (after `python scripts/download_model.py`) starts both containers; `http://localhost:8000` works; works from a phone on the same network.
- [ ] No internet needed at runtime.
- [ ] `pytest -q` green offline; `ruff` clean; smoke test passes against the real model.
- [ ] Safety table in §6.6 passes; crisis input never reaches the LLM.
- [ ] All §9 original changes present and documented.
- [ ] README lets a stranger run it; all `docs/*.md` written; code documented per §10.
- [ ] Architecture diagram exported as an image for the slides.
- [ ] Cold-start time and tokens/sec measured and written down.
- [ ] Slide outline, runbook and video script ready.
- [ ] Zero cost incurred; no mainstream model in the runtime.

---

## 16. Human-only tasks (the agent must list these, not do them)

- [ ] Confirm with the lecturer that "AI in Containers" via Docker Compose on a laptop is acceptable.
- [ ] Get permission to install Docker (and WSL2 on Windows) on the borrowed laptop; check Docker's current licence terms for personal/educational use.
- [ ] Verify the helpline numbers (112, 116 123) before putting them on a slide.
- [ ] Allow port 8000 through the laptop firewall; test the phone connection over a hotspot.
- [ ] Build the actual slides, **upload them to Moodle before the defence day**.
- [ ] Rehearse the talk to ≤ 10 minutes; record the fallback video.
- [ ] Remove personal logins and the project from the borrowed laptop afterwards.

---

## 17. Reference links (verify they still work)

- SmolLM2-1.7B-Instruct (Hugging Face, Apache-2.0): `https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct`
- GGUF quantizations (Q4_K_M ≈ 1.06 GB, ChatML template): `https://huggingface.co/second-state/SmolLM2-1.7B-Instruct-GGUF`
- llama.cpp Docker docs and images (`ghcr.io/ggml-org/llama.cpp:server`): `https://github.com/ggml-org/llama.cpp` → `docs/docker.md`
- FastAPI streaming / SSE: `https://fastapi.tiangolo.com/`
- Docker Compose: `https://docs.docker.com/compose/`
