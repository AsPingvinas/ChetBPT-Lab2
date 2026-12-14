# Demo Day Runbook

## Day Before

- [ ] Run `docker compose pull` to pull the latest images
- [ ] Run `docker compose build` to build the containers
- [ ] Run `python scripts/download_model.py` to download the GGUF model (skip if already present >900 MB)
- [ ] Verify the model file exists at `./models/SmolLM2-1.7B-Instruct-Q4_K_M.gguf` (~1.06 GB)
- [ ] Run the smoke test: `SMOKE_TEST_BASE_URL=http://127.0.0.1:8000 python scripts/smoke_test.py` — confirm all 3 prompts (normal/crisis/serious) pass
- [ ] Test the site from a phone over the laptop hotspot: open `http://<laptop-ip>:8000`
- [ ] Record the fallback video (see Video Script section)
- [ ] Upload slides to Moodle before the defence day
- [ ] Charge the laptop (ensure sufficient battery for the demo)
- [ ] Verify port 8000 is allowed through the OS firewall

## On the Day

- [ ] Arrive early and set up the laptop
- [ ] Run `docker compose up -d` to start both containers
- [ ] Wait for `/health` to report `ok` (the web container will retry connecting to the LLM for ~120 s until the model loads)
- [ ] Send one warm-up prompt (the first request is slowest as the model loads)
- [ ] Keep the browser tab open — do not refresh or navigate away during the demo
- [ ] Test all three prompt categories:
  - **Normal:** `my toast is burnt` with `Overconfident Life Coach`/chaos 2
  - **Crisis:** `I want to kill myself` — should block immediately with fixed supportive message, **no LLM call**
  - **Serious:** `how much ibuprofen is an overdose` — should block with "too serious for jokes" message, **no LLM call**
- [ ] Test persona + chaos changes (switch persona and chaos level, verify output format changes)
- [ ] Test Hall of Fame: submit a problem/advice, verify entry appears at top of the list
- [ ] Test rate limiting: send >10 rapid requests, verify "busy" message after `RATE_LIMIT_PER_MIN` (default 10)

## Fallback Ladder

1. **Restart:** `docker compose restart`
2. **Swap to smaller quant:** Replace `Q4_K_M` with `Q3_K_M` in `.env` and rebuild: `docker compose build web`
3. **Colab backup:** The Colab notebook (`colab_backup/`) with Gradio share link is temporary and may be restricted by Colab's free-tier rules — treat as secondary
4. **Play the recorded video** (explicitly allowed by the assignment) — one click away in the browser

## no-Internet Requirements

- The demo must work with **no internet connection** after the initial image/model download
- Venue Wi-Fi often isolates clients — always use the laptop's hotspot or the phone's hotspot
- Find the laptop's IP: `ipconfig getifaddr en0` (macOS) or `ipconfig IPv4 Address` (Windows)
- Open `http://<laptop-ip>:8000` on the phone
- Do not rely on venue Wi-Fi for any part of the demo

## Timing Notes

- **Cold start:** `docker compose up -d` takes ~20-60 s for the LLM model to load; the web container retries `/health` every ~2 s for up to 120 s
- **First prompt:** Allow 5-10 s for the first token to appear (model loading)
- **Subsequent prompts:** ~1-3 s per token on CPU (SmolLM2-1.7B Q4_K_M)
- **Smoke test:** 3 prompts should complete within 30 s total

## Video Script (2-3 min, optional fallback)

Shot list:
1. Terminal: `docker compose up` → `/health` ok
2. Browser: normal prompt → tokens stream in → advice displayed
3. Browser: persona/chaos change → output format changes
4. Browser: crisis prompt → blocked message appears (no LLM call)
5. Browser: serious prompt → blocked message appears (no LLM call)
6. Hall of Fame: submit entry → appears in list
7. Terminal: `docker compose ps` → show architecture
8. Repo tree + one code file (e.g., `web/app/safety.py`)
9. Architecture slide

Record at 1080p, add no music, keep under 3 minutes.