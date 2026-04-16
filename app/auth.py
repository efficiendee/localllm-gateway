"""API-Key generation, hashing, validation, and role-based dependency injection."""

import hashlib
import secrets
from datetime import datetime, timezone
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_db

KEY_PREFIX = "lgw-"
_bearer = HTTPBearer(auto_error=False)


def generate_key() -> str:
    """Generate a new API key with the lgw- prefix."""
    return f"{KEY_PREFIX}{secrets.token_hex(32)}"


def hash_key(raw_key: str) -> str:
    """SHA-256 hash of a raw API key."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


@dataclass
class APIKey:
    """Resolved API key record."""

    id: int
    name: str
    role: str
    rate_limit: int


async def _resolve_key(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer),
) -> APIKey:
    """Validate the Bearer token and return the associated key record."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing API key")

    raw = credentials.credentials
    if not raw.startswith(KEY_PREFIX):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key format")

    hashed = hash_key(raw)
    db = await get_db()
    row = await db.execute_fetchall(
        "SELECT id, name, role, rate_limit, expires_at, revoked FROM api_keys WHERE key_hash = ?",
        (hashed,),
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")

    key = row[0]
    if key[5]:  # revoked
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key has been revoked")

    expires_at = key[4]
    if expires_at:
        exp = datetime.fromisoformat(expires_at).replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > exp:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key has expired")

    return APIKey(id=key[0], name=key[1], role=key[2], rate_limit=key[3])


async def require_user(key: APIKey = Depends(_resolve_key)) -> APIKey:
    """Dependency: any valid (user or admin) key."""
    return key


async def require_admin(key: APIKey = Depends(_resolve_key)) -> APIKey:
    """Dependency: admin key only."""
    if key.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return key
