"""Admin request logs endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.auth import APIKey, require_admin
from app.database import get_db
from app.models.schemas import LogEntry

router = APIRouter(prefix="/admin/logs", tags=["admin"])


@router.get("", response_model=list[LogEntry])
async def get_logs(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    key_id: int | None = Query(None),
    admin: APIKey = Depends(require_admin),
) -> list[LogEntry]:
    """Retrieve request logs with optional filtering."""
    db = await get_db()

    query = (
        "SELECT l.*, k.name as key_name FROM request_logs l "
        "LEFT JOIN api_keys k ON l.key_id = k.id"
    )
    params: list[int] = []

    if key_id is not None:
        query += " WHERE l.key_id = ?"
        params.append(key_id)

    query += " ORDER BY l.id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    rows = await db.execute_fetchall(query, params)
    return [
        LogEntry(
            id=r[0],
            key_id=r[1],
            method=r[2],
            path=r[3],
            status_code=r[4],
            model=r[5],
            tokens_in=r[6],
            tokens_out=r[7],
            duration_ms=r[8],
            created_at=r[9],
            key_name=r[10] if len(r) > 10 else None,
        )
        for r in rows
    ]
