"""Pydantic models – OpenAI-compatible request and response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ── Chat Completions Request ─────────────────────────────────────────

class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str | list[Any] | None = None
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[Any] | None = None


class ChatCompletionRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    temperature: float | None = None
    top_p: float | None = None
    n: int | None = 1
    stream: bool = False
    stop: str | list[str] | None = None
    max_tokens: int | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None
    user: str | None = None


# ── Chat Completions Response ────────────────────────────────────────

class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChoiceMessage(BaseModel):
    role: str = "assistant"
    content: str | None = None


class Choice(BaseModel):
    index: int = 0
    message: ChoiceMessage
    finish_reason: str | None = "stop"


class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[Choice]
    usage: Usage


# ── Streaming Chunks ─────────────────────────────────────────────────

class DeltaMessage(BaseModel):
    role: str | None = None
    content: str | None = None


class StreamChoice(BaseModel):
    index: int = 0
    delta: DeltaMessage
    finish_reason: str | None = None


class ChatCompletionChunk(BaseModel):
    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: list[StreamChoice]


# ── Models ───────────────────────────────────────────────────────────

class ModelObject(BaseModel):
    id: str
    object: str = "model"
    created: int = 0
    owned_by: str = "ollama"


class ModelListResponse(BaseModel):
    object: str = "list"
    data: list[ModelObject]


# ── Admin Schemas ────────────────────────────────────────────────────

class CreateKeyRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    role: Literal["admin", "user"] = "user"
    rate_limit: int | None = None
    expires_at: str | None = Field(None, description="ISO 8601 datetime (UTC)")


class KeyResponse(BaseModel):
    id: int
    key_prefix: str
    name: str
    role: str
    rate_limit: int
    expires_at: str | None
    revoked: bool
    created_at: str


class CreateKeyResponse(BaseModel):
    key: str
    info: KeyResponse


class PullModelRequest(BaseModel):
    name: str = Field(..., min_length=1, description="Model name, e.g. llama3:8b")


class LogEntry(BaseModel):
    id: int
    key_id: int
    key_name: str | None = None
    method: str
    path: str
    status_code: int | None
    model: str | None
    tokens_in: int | None
    tokens_out: int | None
    duration_ms: float | None
    created_at: str
