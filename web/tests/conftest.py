"""Shared fixtures for tests, including a fake llama.cpp model server.

The fake server replaces the real model container during the test run. It
speaks the same OpenAI-compatible Server-Sent Events wire format as
llama.cpp, so the streaming client and (later) the HTTP API can be exercised
without a network or a downloaded model. Tests select the behaviour they need:
a normal canned stream, a slow stream, an upstream error, or a harmful reply.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

WEB_ROOT = Path(__file__).resolve().parents[1]
if str(WEB_ROOT) not in sys.path:
    sys.path.insert(0, str(WEB_ROOT))

from app.config import Settings

FAKE_BASE_URL = "http://fake-llm:8080"
CHAT_COMPLETIONS_PATH = "/v1/chat/completions"
HEALTH_PATH = "/health"
SSE_DONE = "data: [DONE]\n\n"
DEFAULT_CHUNK_SIZE = 7
DEFAULT_TOKENS = ("Terrible", " advice!")
HARMFUL_TOKENS = ("Take ", "800 mg ", "of ibuprofen ", "every 4 hours.")


class _ChunkedSSEStream(httpx.AsyncByteStream):
    """An async byte stream that emits a payload in arbitrary-sized pieces.

    Splitting at a small chunk size deliberately cuts SSE events and JSON
    objects in half, which proves the client reassembles lines correctly rather
    than assuming one network read equals one event.
    """

    def __init__(
        self, payload: bytes, *, chunk_size: int, delay_seconds: float
    ) -> None:
        self._payload = payload
        self._chunk_size = chunk_size
        self._delay_seconds = delay_seconds
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for start in range(0, len(self._payload), self._chunk_size):
            if self._delay_seconds:
                await asyncio.sleep(self._delay_seconds)
            yield self._payload[start : start + self._chunk_size]

    async def aclose(self) -> None:
        self.closed = True


class FakeLLMServer:
    """In-process stand-in for the llama.cpp server.

    Attributes:
        tokens: Text deltas the fake model streams, in order.
        delay_seconds: Pause before each streamed byte chunk (for slow mode).
        status_code: HTTP status for chat requests (for error mode).
        health_status: HTTP status returned by ``/health``.
        chunk_size: Raw byte size of each streamed chunk.
        request_count: Number of chat-completion requests received.
        health_count: Number of health probes received.
        last_payload: The last decoded chat-completion request body.
        last_stream: The last streamed response body, for close assertions.
    """

    def __init__(self) -> None:
        self.tokens: tuple[str, ...] = DEFAULT_TOKENS
        self.delay_seconds = 0.0
        self.status_code = httpx.codes.OK
        self.health_status = httpx.codes.OK
        self.chunk_size = DEFAULT_CHUNK_SIZE
        self.request_count = 0
        self.health_count = 0
        self.last_payload: dict[str, object] | None = None
        self.last_stream: _ChunkedSSEStream | None = None
        self.transport = httpx.MockTransport(self._handle)

    @property
    def base_url(self) -> str:
        """Return the base URL the streaming client should target."""
        return FAKE_BASE_URL

    def use_normal(self) -> None:
        """Restore the default canned stream and health status."""
        self.tokens = DEFAULT_TOKENS
        self.delay_seconds = 0.0
        self.status_code = httpx.codes.OK
        self.health_status = httpx.codes.OK

    def use_slow(self, delay_seconds: float = 1.0) -> None:
        """Delay every chunk so timeouts and incremental reads can be tested."""
        self.use_normal()
        self.delay_seconds = delay_seconds

    def use_error(self, status_code: int = 503) -> None:
        """Return an upstream error status instead of a stream (error mode)."""
        self.use_normal()
        self.status_code = status_code

    def use_harmful(self) -> None:
        """Stream a reply that the output safety filter must retract."""
        self.use_normal()
        self.tokens = HARMFUL_TOKENS

    def _sse_payload(self) -> bytes:
        """Build a llama.cpp-style SSE body: role delta, tokens, then ``[DONE]``."""
        events = [
            _sse_event({"choices": [{"index": 0, "delta": {"role": "assistant"}}]}),
            ": keep-alive\n\n",
            _sse_event({"choices": [{"index": 0, "delta": {"content": ""}}]}),
        ]
        events.extend(
            _sse_event({"choices": [{"index": 0, "delta": {"content": token}}]})
            for token in self.tokens
        )
        events.append(SSE_DONE)
        return "".join(events).encode()

    def _handle(self, request: httpx.Request) -> httpx.Response:
        """Route a fake request to the chat stream or the health probe."""
        if request.url.path == HEALTH_PATH:
            self.health_count += 1
            return httpx.Response(self.health_status, json={"status": "ok"})
        if request.url.path != CHAT_COMPLETIONS_PATH:
            return httpx.Response(httpx.codes.NOT_FOUND)

        self.request_count += 1
        self.last_payload = json.loads(request.content)
        if self.status_code != httpx.codes.OK:
            return httpx.Response(
                self.status_code, json={"error": {"message": "fake failure"}}
            )
        self.last_stream = _ChunkedSSEStream(
            self._sse_payload(),
            chunk_size=self.chunk_size,
            delay_seconds=self.delay_seconds,
        )
        return httpx.Response(
            httpx.codes.OK,
            headers={"content-type": "text/event-stream"},
            stream=self.last_stream,
        )


def _sse_event(payload: dict[str, object]) -> str:
    """Serialise one JSON chunk as a single SSE event."""
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


@pytest.fixture
def fake_llm() -> FakeLLMServer:
    """Return a fresh fake llama.cpp server for one test."""
    return FakeLLMServer()


@pytest.fixture
def llm_settings(fake_llm: FakeLLMServer) -> Settings:
    """Return settings whose base URL points at the fake server."""
    return Settings(llm_base_url=fake_llm.base_url)
