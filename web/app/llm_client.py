"""Async streaming client for the local llama.cpp model server.

The web container talks to llama.cpp through its OpenAI-compatible
``/v1/chat/completions`` endpoint with ``stream=true``. This module turns the
Server-Sent Events response into an async iterator of text pieces so the API
layer can forward tokens to the browser. It also exposes a startup probe that
waits for the model server to become ready while the GGUF file loads.

Only the model server URL and the validated sampling settings are used here;
user text is never logged by this module.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator, Mapping, Sequence

import httpx

from .config import Settings

CONNECT_TIMEOUT_SECONDS = 5.0
TOTAL_TIMEOUT_SECONDS = 90.0
STARTUP_TIMEOUT_SECONDS = 120.0
STARTUP_RETRY_INTERVAL_SECONDS = 2.0
CHAT_COMPLETIONS_PATH = "/v1/chat/completions"
HEALTH_PATH = "/health"
SSE_DATA_PREFIX = "data:"
SSE_DONE_MARKER = "[DONE]"


class LLMError(RuntimeError):
    """Raised when the model server is unreachable, slow, or returns an error."""


def _timeout() -> httpx.Timeout:
    """Return the HTTP timeout policy: 5 s to connect, 90 s for the rest."""
    return httpx.Timeout(TOTAL_TIMEOUT_SECONDS, connect=CONNECT_TIMEOUT_SECONDS)


def _build_payload(
    messages: Sequence[Mapping[str, str]], settings: Settings
) -> dict[str, object]:
    """Build the OpenAI-style streaming request body from validated settings."""
    return {
        "model": settings.model_file,
        "messages": list(messages),
        "temperature": settings.temperature,
        "top_p": settings.top_p,
        "repeat_penalty": settings.repeat_penalty,
        "max_tokens": settings.max_new_tokens,
        "stream": True,
    }


def _extract_content(line: str) -> str | None:
    """Return a non-empty delta from one SSE line, or ``None`` to skip it.

    Lines that are not ``data:`` payloads (comments, keep-alives) and empty
    deltas are ignored. The ``[DONE]`` marker is signalled with an empty string
    so the caller can stop iterating.
    """
    if not line.startswith(SSE_DATA_PREFIX):
        return None
    data = line[len(SSE_DATA_PREFIX) :].strip()
    if not data:
        return None
    if data == SSE_DONE_MARKER:
        return ""
    try:
        chunk = json.loads(data)
    except json.JSONDecodeError:
        return None
    if not isinstance(chunk, dict):
        return None
    if "error" in chunk:
        raise LLMError("model server reported an error")
    choices = chunk.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    first = choices[0]
    if not isinstance(first, dict):
        return None
    delta = first.get("delta")
    if not isinstance(delta, dict):
        return None
    content = delta.get("content")
    if isinstance(content, str) and content:
        return content
    return None


async def _stream_with_client(
    messages: Sequence[Mapping[str, str]],
    settings: Settings,
    client: httpx.AsyncClient,
) -> AsyncIterator[str]:
    """Stream tokens using an already-created HTTP client."""
    url = f"{settings.llm_base_url}{CHAT_COMPLETIONS_PATH}"
    payload = _build_payload(messages, settings)
    try:
        async with asyncio.timeout(TOTAL_TIMEOUT_SECONDS):
            async with client.stream("POST", url, json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    content = _extract_content(line)
                    if content is None:
                        continue
                    if content == "":
                        return
                    yield content
    except TimeoutError as exc:
        raise LLMError("model server timed out") from exc
    except httpx.HTTPError as exc:
        raise LLMError("model server request failed") from exc


async def stream_chat(
    messages: Sequence[Mapping[str, str]],
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> AsyncIterator[str]:
    """Yield text pieces from a streaming chat completion.

    Args:
        messages: OpenAI-style chat messages (system, few-shot turns, user).
        settings: Validated configuration with the server URL and sampling.
        client: Optional pre-configured HTTP client, useful in tests. When
            omitted, a client is created and closed for this request.

    Yields:
        Non-empty text deltas in the order the server sent them.

    Raises:
        LLMError: If the server is unreachable, returns an error status, or
            takes longer than the total generation timeout.
    """
    if client is not None:
        async for piece in _stream_with_client(messages, settings, client):
            yield piece
        return

    async with httpx.AsyncClient(timeout=_timeout()) as owned_client:
        async for piece in _stream_with_client(messages, settings, owned_client):
            yield piece


async def _probe_once(client: httpx.AsyncClient, base_url: str) -> bool:
    """Return ``True`` when the model server's health endpoint is ready."""
    try:
        response = await client.get(
            f"{base_url}{HEALTH_PATH}", timeout=CONNECT_TIMEOUT_SECONDS
        )
    except httpx.HTTPError:
        return False
    return response.status_code == httpx.codes.OK


async def _wait_until_ready(
    client: httpx.AsyncClient,
    base_url: str,
    deadline: float,
    interval_seconds: float,
) -> bool:
    """Probe ``base_url`` until ready or the deadline passes."""
    while True:
        if await _probe_once(client, base_url):
            return True
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(interval_seconds)


async def wait_for_llm(
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
    timeout_seconds: float = STARTUP_TIMEOUT_SECONDS,
    interval_seconds: float = STARTUP_RETRY_INTERVAL_SECONDS,
) -> bool:
    """Poll the model server until it is ready or the startup budget expires.

    llama.cpp needs time to load the GGUF file after the container starts, so
    the web app must not fail on the first connection attempt.

    Args:
        settings: Configuration containing the model server base URL.
        client: Optional HTTP client to reuse; otherwise one is created.
        timeout_seconds: Maximum time to wait for readiness.
        interval_seconds: Delay between health probes.

    Returns:
        ``True`` if the server became ready in time, otherwise ``False``.
    """
    deadline = time.monotonic() + timeout_seconds
    if client is not None:
        return await _wait_until_ready(
            client, settings.llm_base_url, deadline, interval_seconds
        )

    async with httpx.AsyncClient(timeout=CONNECT_TIMEOUT_SECONDS) as owned_client:
        return await _wait_until_ready(
            owned_client, settings.llm_base_url, deadline, interval_seconds
        )
