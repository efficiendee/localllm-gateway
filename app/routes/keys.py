"""Admin key management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import APIKey, require_admin, generate_key, hash_key
from app.config import settings
from app.database import get_db
from app.models.schemas import CreateKeyRequest, CreateKeyResponse, KeyResponse

router = APIRouter(prefix="/admin/keys", tags=["admin"])


@router.post("", response_model=CreateKeyResponse, status_code=status.HTTP_201_CREATED)
async def create_key(
    body: CreateKeyRequest,
    admin: APIKey = Depends(require_admin),
) -> CreateKeyResponse:
    """Create a new API key."""
    raw_key = generate_key()
    hashed = hash_key(raw_key)
    rate_limit = body.rate_limit if body.rate_limit is not None else settings.rate_limit_rpm

    db = await get_db()
    cursor = await db.execute(
        "INSERT INTO api_keys (key_hash, key_prefix, name, role, rate_limit, expires_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (hashed, raw_key[:8], body.name, body.role, rate_limit, body.expires_at),
    )
    await db.commit()

    row = await db.execute_fetchall("SELECT * FROM api_keys WHERE id = ?", (cursor.lastrowid,))
    r = row[0]

    return CreateKeyResponse(
        key=raw_key,
        info=KeyResponse(
            id=r[0], key_prefix=r[2], name=r[3], role=r[4],
            rate_limit=r[5], expires_at=r[6], revoked=bool(r[7]), created_at=r[8],
        ),
    )


@router.get("", response_model=list[KeyResponse])
async def list_keys(admin: APIKey = Depends(require_admin)) -> list[KeyResponse]:
    """List all API keys (without hashes)."""
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM api_keys ORDER BY id")
    return [
        KeyResponse(
            id=r[0], key_prefix=r[2], name=r[3], role=r[4],
            rate_limit=r[5], expires_at=r[6], revoked=bool(r[7]), created_at=r[8],
        )
        for r in rows
    ]


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def revoke_key(key_id: int, admin: APIKey = Depends(require_admin)) -> Response:
    """Revoke an API key."""
    db = await get_db()
    row = await db.execute_fetchall("SELECT id FROM api_keys WHERE id = ?", (key_id,))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Key not found")
    await db.execute("UPDATE api_keys SET revoked = 1 WHERE id = ?", (key_id,))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
