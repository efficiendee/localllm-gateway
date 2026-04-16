"""POST /v1/chat/completions – OpenAI-compatible chat endpoint."""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.auth import APIKey, require_user
from app.rate_limit import check_rate_limit
from app.models.schemas import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionChunk,
    Choice,
    ChoiceMessage,
    DeltaMessage,
    StreamChoice,
    Usage,
)
from app.services import ollama
from app.database import get_db

router = APIRouter()


async def _log_request(
    key: APIKey,
    method: str,
    path: str,
    status_code: int,
    model: str | None,
    tokens_in: int,
    tokens_out: int,
    duration_ms: float,
) -> None:
    db = await get_db()
    await db.execute(
        "INSERT INTO request_logs (key_id, method, path, status_code, model, tokens_in, tokens_out, duration_ms) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (key.id, method, path, status_code, model, tokens_in, tokens_out, duration_ms),
    )
    await db.commit()


@router.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    key: APIKey = Depends(require_user),
) -> Any:
    """OpenAI-compatible chat completions endpoint."""
    check_rate_limit(key)

    messages = [m.model_dump(exclude_none=True) for m in request.messages]
    start = time.monotonic()
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
    created = int(time.time())

    if request.stream:
        return StreamingResponse(
            _stream_response(
                completion_id=completion_id,
                created=created,
                model=request.model,
                messages=messages,
                key=key,
                temperature=request.temperature,
                top_p=request.top_p,
                stop=request.stop,
                max_tokens=request.max_tokens,
                start=start,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # Non-streaming
    try:
        result = await ollama.chat_completion(
            model=request.model,
            messages=messages,
            temperature=request.temperature,
            top_p=request.top_p,
            stop=request.stop,
            max_tokens=request.max_tokens,
        )
    except Exception as exc:
        await _log_request(key, "POST", "/v1/chat/completions", 502, request.model, 0, 0, _elapsed(start))
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Ollama error: {exc}")

    msg = result.get("message", {})
    prompt_tokens = result.get("prompt_eval_count", 0) or 0
    completion_tokens = result.get("eval_count", 0) or 0

    response = ChatCompletionResponse(
        id=completion_id,
        created=created,
        model=request.model,
        choices=[
            Choice(
                index=0,
                message=ChoiceMessage(role=msg.get("role", "assistant"), content=msg.get("content", "")),
                finish_reason="stop",
            )
        ],
        usage=Usage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        ),
    )

    await _log_request(
        key, "POST", "/v1/chat/completions", 200, request.model,
        prompt_tokens, completion_tokens, _elapsed(start),
    )
    return response


async def _stream_response(
    *,
    completion_id: str,
    created: int,
    model: str,
    messages: list[dict[str, Any]],
    key: APIKey,
    temperature: float | None,
    top_p: float | None,
    stop: str | list[str] | None,
    max_tokens: int | None,
    start: float,
) -> Any:
    """Yield SSE events in OpenAI streaming format."""
    tokens_out = 0

    try:
        # Initial chunk with role
        first_chunk = ChatCompletionChunk(
            id=completion_id,
            created=created,
            model=model,
            choices=[StreamChoice(index=0, delta=DeltaMessage(role="assistant"), finish_reason=None)],
        )
        yield f"data: {first_chunk.model_dump_json()}\n\n"

        async for part in ollama.chat_completion_stream(
            model=model,
            messages=messages,
            temperature=temperature,
            top_p=top_p,
            stop=stop,
            max_tokens=max_tokens,
        ):
            content = part.get("message", {}).get("content", "")
            done = part.get("done", False)

            if content:
                tokens_out += 1
                chunk = ChatCompletionChunk(
                    id=completion_id,
                    created=created,
                    model=model,
                    choices=[StreamChoice(index=0, delta=DeltaMessage(content=content), finish_reason=None)],
                )
                yield f"data: {chunk.model_dump_json()}\n\n"

            if done:
                final_chunk = ChatCompletionChunk(
                    id=completion_id,
                    created=created,
                    model=model,
                    choices=[StreamChoice(index=0, delta=DeltaMessage(), finish_reason="stop")],
                )
                yield f"data: {final_chunk.model_dump_json()}\n\n"
                break

        yield "data: [DONE]\n\n"

    except Exception:
        yield "data: [DONE]\n\n"

    await _log_request(key, "POST", "/v1/chat/completions", 200, model, 0, tokens_out, _elapsed(start))


def _elapsed(start: float) -> float:
    return round((time.monotonic() - start) * 1000, 2)
