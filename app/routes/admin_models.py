"""Admin model management endpoints (pull / delete)."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse

from app.auth import APIKey, require_admin
from app.models.schemas import PullModelRequest
from app.services import ollama

router = APIRouter(prefix="/admin/models", tags=["admin"])


@router.post("/pull")
async def pull_model(
    body: PullModelRequest,
    admin: APIKey = Depends(require_admin),
) -> StreamingResponse:
    """Pull a model from the Ollama registry (streaming progress)."""

    async def _stream():
        try:
            async for line in ollama.pull_model(body.name):
                yield line + "\n"
        except Exception as exc:
            yield json.dumps({"error": str(exc)}) + "\n"

    return StreamingResponse(_stream(), media_type="application/x-ndjson")


@router.delete("/{name:path}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_model(
    name: str,
    admin: APIKey = Depends(require_admin),
) -> Response:
    """Delete a model from Ollama."""
    try:
        await ollama.delete_model(name)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Ollama error: {exc}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
