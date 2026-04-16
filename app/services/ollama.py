"""Ollama HTTP client – translates between OpenAI format and Ollama API."""

from __future__ import annotations

from typing import Any, AsyncIterator

import httpx

from app.config import settings

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            base_url=settings.ollama_base_url,
            timeout=httpx.Timeout(connect=10.0, read=300.0, write=10.0, pool=10.0),
        )
    return _client


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _to_ollama_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert OpenAI-style messages to Ollama format."""
    out: list[dict[str, Any]] = []
    for m in messages:
        out.append({"role": m["role"], "content": m.get("content") or ""})
    return out


async def chat_completion(
    model: str,
    messages: list[dict[str, Any]],
    *,
    temperature: float | None = None,
    top_p: float | None = None,
    stop: str | list[str] | None = None,
    max_tokens: int | None = None,
) -> dict[str, Any]:
    """Non-streaming chat completion via Ollama /api/chat."""
    body: dict[str, Any] = {
        "model": model,
        "messages": _to_ollama_messages(messages),
        "stream": False,
    }
    options: dict[str, Any] = {}
    if temperature is not None:
        options["temperature"] = temperature
    if top_p is not None:
        options["top_p"] = top_p
    if stop is not None:
        options["stop"] = stop if isinstance(stop, list) else [stop]
    if max_tokens is not None:
        options["num_predict"] = max_tokens
    if options:
        body["options"] = options

    client = _get_client()
    resp = await client.post("/api/chat", json=body)
    resp.raise_for_status()
    return resp.json()


async def chat_completion_stream(
    model: str,
    messages: list[dict[str, Any]],
    *,
    temperature: float | None = None,
    top_p: float | None = None,
    stop: str | list[str] | None = None,
    max_tokens: int | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Streaming chat completion via Ollama /api/chat (NDJSON)."""
    body: dict[str, Any] = {
        "model": model,
        "messages": _to_ollama_messages(messages),
        "stream": True,
    }
    options: dict[str, Any] = {}
    if temperature is not None:
        options["temperature"] = temperature
    if top_p is not None:
        options["top_p"] = top_p
    if stop is not None:
        options["stop"] = stop if isinstance(stop, list) else [stop]
    if max_tokens is not None:
        options["num_predict"] = max_tokens
    if options:
        body["options"] = options

    client = _get_client()
    async with client.stream("POST", "/api/chat", json=body) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if not line.strip():
                continue
            import json
            yield json.loads(line)


async def list_models() -> list[dict[str, Any]]:
    """List local models via Ollama /api/tags."""
    client = _get_client()
    resp = await client.get("/api/tags")
    resp.raise_for_status()
    data = resp.json()
    return data.get("models", [])


async def pull_model(name: str) -> AsyncIterator[str]:
    """Pull a model via Ollama /api/pull (streaming progress)."""
    client = _get_client()
    async with client.stream("POST", "/api/pull", json={"name": name}) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if line.strip():
                yield line


async def delete_model(name: str) -> None:
    """Delete a model via Ollama /api/delete."""
    client = _get_client()
    resp = await client.request("DELETE", "/api/delete", json={"name": name})
    resp.raise_for_status()
