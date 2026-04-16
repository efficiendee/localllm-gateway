"""GET /v1/models – OpenAI-compatible model listing."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import APIKey, require_user
from app.rate_limit import check_rate_limit
from app.models.schemas import ModelListResponse, ModelObject
from app.services import ollama

router = APIRouter()


@router.get("/v1/models", response_model=ModelListResponse)
async def list_models(key: APIKey = Depends(require_user)) -> ModelListResponse:
    """List available models in OpenAI format."""
    check_rate_limit(key)

    try:
        models = await ollama.list_models()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Ollama error: {exc}")

    data = [
        ModelObject(
            id=m.get("name", m.get("model", "unknown")),
            created=0,
            owned_by="ollama",
        )
        for m in models
    ]
    return ModelListResponse(data=data)
