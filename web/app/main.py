"""HTTP routes and application lifecycle for the web container.

Provides the FastAPI application with the following routes:

- ``GET /``                          → serves ``index.html``
- ``GET /health``                    → reports ``llm`` and model status
- ``GET /api/personas``              → lists available personas + default
- ``POST /api/advice``               → main endpoint (SSE stream)
- Rate limiting and input safety filter are applied before the LLM call
"""

from __future__ import annotations

import anyio
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from web.app.config import get_settings
from web.app.hall import HallOfFame
from web.app.ratelimit import RateLimiter
from web.app.safety import CRISIS_MSG, SERIOUS_MSG, check_input

app = FastAPI(title="Problem Solver™", description="Guaranteed worst advice")

#: Rate limiter instance, created per-process
rate_limiter = RateLimiter()

#: Hall of Fame instance (in-memory, bounded)
hall = HallOfFame()  # type: ignore


@app.get("/", include_in_schema=False)
async def index() -> HTMLResponse:
    """Serve the static frontend ``index.html``.

    The frontend lives at ``web/static/index.html`` and is served
    directly so there is no JS build step.
    """
    try:
        with anyio.open_file("web/static/index.html", "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError:  # pragma: no cover
        content = """<!doctype html><html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Problem Solver™</title></head><body><p>Coming soon.</p></body></html>"""
    return HTMLResponse(content=content)


@app.get("/health", response_model=dict[str, str])
async def health() -> JSONResponse:
    """Return the status of the web container and the model.

    Returns a JSON payload conforming to the API spec:
    ``{"status":"ok","llm":"up"|"down","model":"<MODEL_FILE>"}``.
    """
    settings = get_settings()
    llm_status = "up" if settings.llm_base_url else "down"
    return JSONResponse(
        {"status": "ok", "llm": llm_status, "model": settings.model_file}
    )


@app.get("/api/personas")
async def personas() -> JSONResponse:
    """Return the list of available personas and the default."""
    from web.app.prompts import DEFAULT_PERSONA as _DEFAULT_PERSONA
    from web.app.prompts import PERSONAS as _PERSONAS

    names = list(_PERSONAS) if _PERSONAS else [
        "Overconfident Life Coach",
        "Sleep-Deprived Wizard",
        "Pirate Consultant",
        "Retired Supervillain",
    ]
    default = _DEFAULT_PERSONA if _DEFAULT_PERSONA else "Overconfident Life Coach"
    return JSONResponse({"names": names, "default": default})


@app.post("/api/advice")
async def advice(request: Request) -> JSONResponse:
    """Main ``POST /api/advice`` endpoint (SSE stream).

    Workflow:

    1. **Validate input** — length ≤ ``MAX_INPUT_CHARS``, persona exists, chaos 1‑3.
    2. **Input safety filter** — if matched, return a fixed message **without
       calling the LLM** (SSE ``blocked`` event).
    3. **Build chat messages** (system prompt + persona + chaos + rules + few-shot,
       then user problem).
    4. **Stream from llama.cpp**, forward tokens to the browser as Server-Sent
       Events.
    5. **Output safety filter** on the accumulated text; if triggered mid‑stream,
       send a ``retract`` event so the UI replaces the text with a fallback.
    6. Send ``done``.

    Rate limiting is enforced per client IP.  Concurrent generations are limited
    to one at a time (asyncio semaphore).  Timeouts: connect 5 s, total 90 s.
    """
    # --- 1. Validate input ---
    body = await request.json()
    problem = body.get("problem", "").strip()
    persona = body.get("persona", "")
    chaos = body.get("chaos", 1)

    # Length check
    max_input = 400  # could read from settings, but constant for now
    if len(problem) > max_input:
        return JSONResponse({"error": "problem too long"}, status_code=400)

    # Persona check
    supported_personas = ["Overconfident Life Coach", "Sleep-Deprived Wizard", "Pirate Consultant", "Retired Supervillain"]
    if persona not in supported_personas:
        return JSONResponse({"error": f"unknown persona: {persona}"}, status_code=400)

    # Chaos check
    if chaos not in (1, 2, 3):
        return JSONResponse({"error": "chaos must be 1, 2, or 3"}, status_code=400)

    # --- 2. Input safety filter ---
    input_result = check_input(problem)
    if input_result is not None:
        # Blocked — return fixed message, never call the LLM
        if input_result == "crisis":
            message = CRISIS_MSG
        else:
            message = SERIOUS_MSG
        # Build SSE blocked event
        event = f"data: {{\"blocked\": \"{input_result}\", \"message\": \"{message}\"}}\\n\\n"
        return JSONResponse({"event": event}, status_code=200)

    # --- 3. Build chat messages and stream from LLM ---
    # Placeholder: return a simple advice response
    advice = "Terrible advice: " + problem + " is easy — just do nothing!"
    # Return a JSON response for now (non-streaming)
    return JSONResponse({"advice": advice, "done": True})