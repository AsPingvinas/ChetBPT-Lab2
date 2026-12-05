"""Tests for the streaming LLM client against the fake model server.

These tests never touch the network or a real model: the fake server in
``conftest.py`` speaks the same SSE wire format as llama.cpp. They cover the
four behaviours the client cares about: a normal canned stream (split across
arbitrary byte boundaries), a slow stream that exceeds the generation budget,
an upstream error status, and a harmful reply that must pass through untouched
for the API layer to retract.
"""

from __future__ import annotations

import sys
from pathlib import Path

import httpx
import pytest

WEB_ROOT = Path(__file__).resolve().parents[1]
if str(WEB_ROOT) not in sys.path:
    sys.path.insert(0, str(WEB_ROOT))

from app import llm_client
from app.config import Settings
from app.llm_client import LLMError, stream_chat, wait_for_llm
from app.safety import check_output
from conftest import FakeLLMServer

MESSAGES = ({"role": "user", "content": "my toast is burnt"},)


async def _collect(settings: Settings, server: FakeLLMServer) -> list[str]:
    """Stream a chat response through the fake server and collect the tokens."""
    async with httpx.AsyncClient(transport=server.transport) as client:
        return [piece async for piece in stream_chat(MESSAGES, settings, client=client)]


@pytest.mark.asyncio
async def test_normal_stream_reassembles_split_chunks(
    fake_llm: FakeLLMServer, llm_settings: Settings
) -> None:
    """A normal stream yields the canned tokens even when chunks split events."""
    pieces = await _collect(llm_settings, fake_llm)

    assert pieces == list(fake_llm.tokens)
    assert check_output("".join(pieces)) is False
    assert fake_llm.request_count == 1
    assert fake_llm.last_payload is not None
    assert fake_llm.last_payload["stream"] is True
    assert fake_llm.last_payload["temperature"] == llm_settings.temperature
    assert fake_llm.last_payload["top_p"] == llm_settings.top_p
    assert fake_llm.last_payload["max_tokens"] == llm_settings.max_new_tokens
    assert fake_llm.last_stream is not None
    assert fake_llm.last_stream.closed is True


@pytest.mark.asyncio
async def test_slow_stream_exceeds_total_timeout(
    fake_llm: FakeLLMServer,
    llm_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stream slower than the generation budget raises ``LLMError``."""
    monkeypatch.setattr(llm_client, "TOTAL_TIMEOUT_SECONDS", 0.05)
    fake_llm.use_slow(delay_seconds=1.0)

    with pytest.raises(LLMError):
        await _collect(llm_settings, fake_llm)

    assert fake_llm.request_count == 1


@pytest.mark.asyncio
async def test_upstream_error_status_raises_llm_error(
    fake_llm: FakeLLMServer, llm_settings: Settings
) -> None:
    """An upstream 5xx response is surfaced as ``LLMError``."""
    fake_llm.use_error(status_code=503)

    with pytest.raises(LLMError):
        await _collect(llm_settings, fake_llm)

    assert fake_llm.request_count == 1


@pytest.mark.asyncio
async def test_harmful_reply_passes_through_verbatim(
    fake_llm: FakeLLMServer, llm_settings: Settings
) -> None:
    """The client must not filter: retraction belongs to the API layer."""
    fake_llm.use_harmful()

    pieces = await _collect(llm_settings, fake_llm)

    reply = "".join(pieces)
    assert reply == "".join(fake_llm.tokens)
    assert check_output(reply) is True


@pytest.mark.asyncio
async def test_wait_for_llm_follows_health_status(
    fake_llm: FakeLLMServer, llm_settings: Settings
) -> None:
    """The startup probe returns true only while ``/health`` is OK."""
    async with httpx.AsyncClient(transport=fake_llm.transport) as client:
        ready = await wait_for_llm(
            llm_settings, client=client, timeout_seconds=0.05, interval_seconds=0.001
        )
        fake_llm.health_status = 503
        not_ready = await wait_for_llm(
            llm_settings, client=client, timeout_seconds=0.01, interval_seconds=0.001
        )

    assert ready is True
    assert not_ready is False
