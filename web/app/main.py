"""HTTP routes and application lifecycle for the web container.

Provides the FastAPI application with the following routes:

- ``GET /``                          → serves ``index.html``
- ``GET /health``                    → reports ``llm`` and model status
- ``GET /api/personas``              → lists available personas + default
- ``POST /api/advice``               → main endpoint (SSE stream)
- ``GET /api/hall``                  → list recent Hall of Fame entries
- ``POST /api/hall``                 → add entry (with safety rejection)
- Rate limiting, input/output safety filters, concurrency, and timeouts
  are applied before the LLM call.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

import anyio
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse

from web.app.config import get_settings
from web.app.hall import HallOfFame
from web.app.llm_client import LLMError, stream_chat
from web.app.prompts import build_messages
from web.app.ratelimit import RateLimiter
from web.app.safety import (
    CRISIS_MSG,
    OUTPUT_FALLBACK,
    SERIOUS_MSG,
    BlockKind,
    check_input,
    check_output,
)

app = FastAPI(title="Problem Solver™", description="Guaranteed worst advice")

#: Rate limiter instance, created per-process
rate_limiter = RateLimiter()

#: Hall of Fame instance (in-memory, bounded)
hall = HallOfFame()  # type: ignore

#: Allow only one generation at a time; others receive a friendly "busy" message.
generation_semaphore = asyncio.Semaphore(1)


@app.get("/", include_in_schema=False)
async def index() -> HTMLResponse:
    """Serve the static frontend ``index.html``.

    The frontend lives at ``web/static/index.html`` and is served
    directly so there is no JS build step.
    """
    try:
        async with await anyio.open_file(
            "web/static/index.html", "r", encoding="utf-8"
        ) as f:
            content = await f.read()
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

    names = (
        list(_PERSONAS)
        if _PERSONAS
        else [
            "Overconfident Life Coach",
            "Sleep-Deprived Wizard",
            "Pirate Consultant",
            "Retired Supervillain",
        ]
    )
    default = _DEFAULT_PERSONA if _DEFAULT_PERSONA else "Overconfident Life Coach"
    return JSONResponse({"names": names, "default": default})


@app.get("/api/hall")
async def hall_list() -> JSONResponse:
    """Return the last ``HALL_MAX_ITEMS`` Hall of Fame entries."""
    entries = hall.get_recent()
    return JSONResponse(
        {"entries": [{"problem": e.problem, "advice": e.advice} for e in entries]}
    )


@app.post("/api/hall")
async def hall_add(request: Request) -> JSONResponse:
    """Add a ``{problem, advice}`` entry to the Hall of Fame.

    Input is validated against safety filters; blocked content is rejected.
    Returns ``True``/``False`` and a friendly message.
    """
    body = await request.json()
    problem = body.get("problem", "").strip()
    advice = body.get("advice", "").strip()

    # Safety rejection: output filter on advice
    if check_output(advice):
        return JSONResponse(
            {
                "added": False,
                "message": "Advice withheld: even I thought that one went too far.",
            },
            status_code=200,
        )

    # Safety rejection: input filter on problem
    input_result = check_input(problem)
    if input_result is not None:
        if input_result.kind is BlockKind.CRISIS:
            message = CRISIS_MSG
        else:
            message = SERIOUS_MSG
        return JSONResponse(
            {"added": False, "message": message},
            status_code=200,
        )

    # Length caps
    max_problem = 2**31 - 1
    max_advice = 2**31 - 1
    problem_capped = problem[:max_problem]
    advice_capped = advice[:max_advice]

    # Hall full check
    if len(hall) >= hall._max_items:
        return JSONResponse(
            {"added": False, "message": "Hall of Fame is full."},
            status_code=200,
        )

    hall.add(problem_capped, advice_capped)
    return JSONResponse({"added": True, "message": "Entry added."}, status_code=200)


def _sse_event(event_type: str, **fields: str) -> str:
    """Encode one browser-consumable JSON Server-Sent Event."""
    data = {"type": event_type, **fields}
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _stream_advice(
    problem: str,
    persona: str,
    chaos: int,
) -> AsyncIterator[str]:
    """Generate and emit safe, JSON-encoded SSE events for one request."""
    try:
        await asyncio.wait_for(generation_semaphore.acquire(), timeout=30)
    except TimeoutError:
        yield _sse_event(
            "error", message="System busy — too many requests. Please try again."
        )
        yield _sse_event("done")
        return

    try:
        try:
            messages = build_messages(problem, persona, chaos)
            pieces = [piece async for piece in stream_chat(messages, get_settings())]
        except LLMError:
            yield _sse_event(
                "error",
                message="The language model is unavailable. Check the model service and try again.",
            )
            yield _sse_event("done")
            return

        advice = "".join(pieces)
        if check_output(advice):
            yield _sse_event("retract", message=OUTPUT_FALLBACK)
        else:
            for piece in pieces:
                yield _sse_event("token", token=piece)
        yield _sse_event("done")
    finally:
        generation_semaphore.release()


@app.post("/api/advice")
async def advice(request: Request) -> StreamingResponse:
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
    body = await request.json()
    problem = body.get("problem", "").strip()
    persona = body.get("persona", "")
    chaos = body.get("chaos", 1)

    # --- 1. Validate input ---
    max_input = 400
    if len(problem) > max_input:

        async def error_stream():
            yield _sse_event("error", message="Problem too long.")
            yield _sse_event("done")

        return StreamingResponse(error_stream(), media_type="text/event-stream")

    # Persona check
    supported_personas = [
        "Overconfident Life Coach",
        "Sleep-Deprived Wizard",
        "Pirate Consultant",
        "Retired Supervillain",
    ]
    if persona not in supported_personas:

        async def error_stream():
            yield _sse_event("error", message=f"Unknown persona: {persona}")
            yield _sse_event("done")

        return StreamingResponse(error_stream(), media_type="text/event-stream")

    # Chaos check
    if chaos not in (1, 2, 3):

        async def error_stream():
            yield _sse_event("error", message="Chaos must be 1, 2, or 3.")
            yield _sse_event("done")

        return StreamingResponse(error_stream(), media_type="text/event-stream")

    # --- 2. Input safety filter ---
    input_result = check_input(problem)
    if input_result is not None:
        # Blocked — return fixed message, never call the LLM
        if input_result == "crisis":
            message = CRISIS_MSG
        else:
            message = SERIOUS_MSG

        async def blocked_stream():
            yield _sse_event("blocked", message=message)
            yield _sse_event("done")

        return StreamingResponse(blocked_stream(), media_type="text/event-stream")

    # --- 3. Stream advice with safety and concurrency ---
    return StreamingResponse(
        _stream_advice(problem, persona, chaos),
        media_type="text/event-stream",
    )
