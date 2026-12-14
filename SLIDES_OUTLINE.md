# Slide Outline — Problem Solver™ (≤ 10 minutes)

## 0:00–1:00 — Idea + Chosen Model (1 min)
- **Topic:** AI integration in built systems
- **Model:** `HuggingFaceTB/SmolLM2-1.7B-Instruct` (Hugging Face's own small open model, Apache-2.0)
- **Why non-mainstream:** Not GPT, Gemini, Grok, or Claude; open license; GitHub/Hugging Face hosted
- **Key point:** Assignment requires non-mainstream model; SmolLM2 is small enough for CPU (~1 GB quantized)

## 1:00–2:30 — Integration Method: AI in Containers (1.5 min)
- **Method:** "AI in Containers" — explicitly one method only
- **Architecture diagram:** Mermaid flowchart showing Browser → Web container (FastAPI) → LLM container (llama.cpp) → Models volume
- **Key point:** Two-container Docker Compose setup; `docker compose up` brings both services up
- **Ports:** Web on `0.0.0.0:8000`, LLM on `127.0.0.1:8080`

## 2:30–4:00 — Technology Choices with Reasoning (1.5 min)
- **SmolLM2-1.7B-Instruct:** Small enough for borrowed laptop CPU (≈1 GB quantized), open license, not a mainstream vendor model. Trade-off: weaker quality/humour vs. big models.
- **llama.cpp server:** One official container, OpenAI-compatible HTTP API, runs on CPU, streams tokens via SSE. Easier than building PyTorch/transformers image.
- **Docker Compose:** Directly demonstrates "AI in Containers" method; whole system rebuilds on any laptop with two commands.
- **FastAPI + plain HTML:** Tiny image, no JS build tooling, phone-friendly. Gradio was considered but heavier to containerize and hides the HTTP layer the assignment wants to show.
- **Rejected options:** Paid/hosted APIs (forbidden for cost); Hugging Face Spaces (Gradio/Docker Spaces need paid plan now); free Colab + Gradio share link (works but free Colab discourages serving a web UI and runtimes are temporary).

## 4:00–5:00 — Original Changes (§9) (1 min)
- **Visual slide:** 8 own contributions marked visually
- **Contributions:**
  1. Two-layer safety system (input filter bypasses LLM, output filter with mid-stream retraction)
  2. SSE streaming with retraction events
  3. Hall of Fame feature (with content checks)
  4. Rate limiting + single-generation queue
  5. Prompt design with few-shot examples and strict output format
  6. Documented HTTP API
  7. Automated test suite with fake LLM
  8. Reproducible two-command deployment

## 5:00–8:30 — Live Demo (3.5 min)
- **Demo flow:**
  1. Normal prompt → tokens stream → advice displayed
  2. Persona + chaos change → output format adapts
  3. Crisis prompt → blocked message, no LLM call
  4. Serious prompt → blocked message, no LLM call
  5. `docker compose ps` / architecture in action
- **Key behaviors to show:** SSE token streaming, `retract` event replacing unsafe output, `blocked` input filter, rate limiting after 10 requests/min, Hall of Fame entry addition

## 8:30–10:00 — Lessons Learned + Q&A (1.5 min)
- **Small-model quality:** Humour limited; format enforcement via few-shot + strict prompt
- **Keyword-filter limits:** Bypassable; miss paraphrases and most Lithuanian; reduce risk but don't guarantee safety
- **Honest limits:** Labelled "entertainment only"; two-layer filters are best-effort
- **One method only:** "AI in Containers" via Docker Compose — name one method only in talk
- **Q&A**

**Total duration:** exactly 10 minutes
**One method named only:** "AI in Containers"