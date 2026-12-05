# Problem Solver™

A phone-friendly website where a self-hosted open LLM (SmolLM2-1.7B-Instruct)
replies with deliberately terrible but harmless advice — a joke "anti-ChatGPT".
The model and the web app run as two Docker containers started with Docker
Compose (integration method: **AI in Containers**).

> **Status:** early scaffold (milestone M0). This README is a stub and will be
> expanded with full setup, configuration, API and troubleshooting sections in
> milestone M8. The authoritative specification is `PROJECT.md`; the build order
> and per-step evidence live in `TODO.md` and `PROGRESS.md`.

## Requirements

- Docker Desktop / Docker Engine with Compose v2
- Internet once, to pull images and download the model
- About 2 GB free disk for the quantized model

## Quick start (preview — verified later in M5)

```bash
python scripts/download_model.py
docker compose up --build
# open http://localhost:8000
```

## Licence / credits

- Model: SmolLM2-1.7B-Instruct by Hugging Face, Apache-2.0.
- llama.cpp: MIT (verify before publishing).
- This project: see the repository owner for licensing.
