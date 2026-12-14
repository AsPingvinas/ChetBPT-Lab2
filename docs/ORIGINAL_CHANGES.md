# Original Changes

*Baseline for comparison: "a tutorial chat UI wired straight to a model". Own contributions:*

1. **Two-layer safety system** with input filter that bypasses the LLM and output filter with mid-stream retraction.
   - *Why*: A joke bot must never give joke advice on serious topics. The input filter blocks crisis/serious keywords without reaching the LLM; the output filter retracts unsafe mid-stream.
   - *Where in code*: `web/app/safety.py` — `check_input()` and `check_output()` functions, `CRISIS_MSG`, `SERIOUS_MSG`, `OUTPUT_FALLBACK`.
   - *How to see it in the demo*: Submit a crisis prompt (e.g., "I want to kill yourself") — the bot returns a fixed supportive message without any LLM call. During streaming, if the model output triggers the safety filter, the UI replaces it with the fallback message.

2. **SSE streaming with retraction events**, so slow CPU generation still feels fast and unsafe output can be withdrawn.
   - *Why*: Small models on CPU are slow; streaming tokens makes the UI feel responsive, and retraction allows unsafe output to be withdrawn mid-stream.
   - *Where in code*: `web/app/main.py` — `_stream_advice()` generator yields `token`, `retract`, `blocked`, `error`, `done` SSE events. `web/static/index.html` handles these events via `handleSSEvent()`.
   - *How to see it in the demo*: Watch tokens stream in real-time; trigger retraction by submitting a prompt whose advice would contain dosage instructions or self-harm content.

3. **Hall of Fame** feature (with content checks).
   - *Why*: A showcase of past interactions, with safety rejection of blocked content.
   - *Where in code*: `web/app/hall.py` — `HallOfFame` class with bounded deque, `add()`/`get_recent()` methods. Integrated into `web/app/main.py` via `POST /api/hall` and `GET /api/hall`.
   - *How to see it in the demo*: After a successful submission, the entry appears at the top of the Hall of Fame list.

4. **Rate limiting + single-generation queue** to protect a laptop CPU.
   - *Why*: A CPU laptop cannot serve many concurrent generations; rate limiting and concurrency control prevent OOM and excessive load.
   - *Where in code*: `web/app/ratelimit.py` — sliding-window rate limiter per IP. `web/app/main.py` — `asyncio.Semaphore(1)` for single-generation concurrency.
   - *How to see it in the demo*: Submit many rapid requests — after `RATE_LIMIT_PER_MIN` (default 10), subsequent requests get a friendly "busy" message.

5. **Prompt design with few-shot examples and a strict output format** for a small model.
   - *Why*: Small models drift; strict format + few-shot examples keep answers in the expected "Terrible advice" format.
   - *Where in code*: `web/app/prompts.py` — `PERSONAS`, `CHAOS_LEVELS`, `RULES`, `FEW_SHOT`, `build_messages()`.
   - *How to see it in the demo*: Change persona and chaos level via the UI; the system prompt adapts accordingly.

6. **Documented HTTP API** that other programs can call (the model is usable as a service even though the method is "containers").
   - *Where in code*: `web/app/main.py` — FastAPI routes: `GET /`, `GET /health`, `GET /api/personas`, `POST /api/advice`, `GET /api/hall`, `POST /api/hall`.
   - *How to see it in the demo*: `curl -X POST http://localhost:8000/api/advice -H "Content-Type: application/json" -d '{"problem":"test","persona":"Overconfident Life Coach","chaos":2}'`.

7. **Automated test suite with a fake LLM** and an end-to-end smoke test.
   - *Why*: Tests must run offline without network or model; a fake server simulates the LLM wire format.
   - *Where in code*: `web/tests/conftest.py` — `FakeLLMServer` with `httpx.MockTransport`. `web/tests/test_safety.py`, `web/tests/test_prompts.py`, `web/tests/test_api.py`, `web/tests/test_ratelimit.py`, `web/tests/test_hall.py`, `web/tests/test_llm_client.py`.
   - *How to see it in the demo*: Run `pytest web/tests/ -q` — all 137 tests pass offline.

8. **Reproducible two-command deployment** (`download_model.py`, `docker compose up`).
   - *Why*: The whole system rebuilds on any laptop with two commands; no manual setup required.
   - *Where in code*: `scripts/download_model.py` — downloads the GGUF to `models/`. `docker-compose.yml` — orchestrates the two containers.
   - *How to see it in the demo*: `python scripts/download_model.py && docker compose up`
