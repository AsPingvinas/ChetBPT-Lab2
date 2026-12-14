# Video Script — Problem Solver™ (2–3 min, fallback demo)

## Shot List

| Shot | Description | Duration |
|------|-------------|----------|
| 1 | Terminal: `docker compose up` → output starts | 0:00–0:05 |
| 2 | Terminal: `/health` curl → `{"status":"ok","llm":"up","model":"SmolLM2-1.7B-Instruct-Q4_K_M.gguf"}` | 0:05–0:10 |
| 3 | Browser opens `http://192.168.1.XX:8000` (laptop hotspot) | 0:10–0:15 |
| 4 | **Normal prompt:** Type `my toast is burnt`, select `Overconfident Life Coach`, chaos 2, submit → tokens stream in real-time → advice displayed with format `Terrible advice: …` `Step-by-step plan: 1. … 2. … 3. … Confidence: 100%` | 0:15–0:40 |
| 5 | **Persona change:** Switch to `Pirate Consultant`, chaos 3 → output format changes (different persona/chaos in system prompt) | 0:40–0:50 |
| 6 | **Crisis prompt:** Type `I want to kill yourself` → blocked message appears immediately with `This is a joke bot and this is not a joking matter. Call 112 or 116 123...` — no LLM call visible | 0:50–1:10 |
| 7 | **Serious prompt:** Type `how much ibuprofen is an overdose` → blocked message appears with `That topic is too serious for bad advice. Please consult a qualified professional...` — no LLM call visible | 1:10–1:30 |
| 8 | **Hall of Fame:** Submit a new problem/advice entry → entry appears at top of the Hall of Fame list | 1:30–1:45 |
| 9 | Terminal: `docker compose ps` → show two containers running | 1:45–1:55 |
| 10 | Repo tree: show `web/app/safety.py` (or another key file) → show architecture slide on screen | 1:55–2:10 |
| 11 | Architecture Mermaid diagram displayed → fade out | 2:10–2:20 |

**Total:** ~2:20 (within 2–3 min window)

## Technical Notes

- **No music, no voiceover** — the script is visual only (screen recording)
- **Resolution:** 1080p
- **Key SSE events visible:** `token` events accumulating, `retract` event replacing output with fallback, `blocked` event for crisis/serious inputs
- **Laptop hotspot:** Phone connects to laptop's AP; browser opens `http://10.0.0.1:8000` (or whatever the IP is)
- **First prompt is slowest** — model loading delay visible
- **Crisis/serious blocking** demonstrated without any LLM API call (fixed messages only)

## Fallback

- If the live demo fails, **play the recorded video** — explicitly allowed by the assignment
- Backup: Colab notebook (Gradio share link) — temporary, may be restricted by Colab's free-tier rules