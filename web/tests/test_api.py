"""Tests for the FastAPI routes using a fake model server."""

from __future__ import annotations

import json

import httpx
import pytest

from web.app import main
from web.app.config import Settings


@pytest.mark.asyncio
async def test_homepage_serves_static_html() -> None:
    """The homepage route serves the configured static index page."""
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as client:
        response = await client.get("/")

    assert response.status_code == 200
    assert "<!doctype html>" in response.text


@pytest.mark.asyncio
async def test_advice_uses_llm_and_emits_json_sse(
    monkeypatch: pytest.MonkeyPatch,
    fake_llm,
    llm_settings: Settings,
) -> None:
    """The advice route calls the model and returns events the UI can parse."""
    real_stream_chat = main.stream_chat
    monkeypatch.setattr(main, "get_settings", lambda: llm_settings)

    async def stream_from_fake_llm(messages, settings):
        async with httpx.AsyncClient(transport=fake_llm.transport) as client:
            async for piece in real_stream_chat(messages, settings, client=client):
                yield piece

    monkeypatch.setattr(main, "stream_chat", stream_from_fake_llm)
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as client:
        response = await client.post(
            "/api/advice",
            json={
                "problem": "My toast is burnt",
                "persona": "Overconfident Life Coach",
                "chaos": 2,
            },
        )

    events = [
        json.loads(line.removeprefix("data: "))
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert response.status_code == 200
    assert [event["type"] for event in events] == ["token", "token", "done"]
    assert "".join(event.get("token", "") for event in events) == "Terrible advice!"
    assert fake_llm.request_count == 1
    assert fake_llm.last_stream is not None and fake_llm.last_stream.closed
