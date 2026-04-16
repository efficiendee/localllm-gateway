"""LocalLLM Gateway – FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import get_db, close_db
from app.services.ollama import close_client
from app.routes import chat, models, keys, admin_models, logs


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup / shutdown lifecycle."""
    await get_db()  # ensure tables exist
    yield
    await close_db()
    await close_client()


app = FastAPI(
    title="LocalLLM Gateway",
    description="OpenAI-compatible API gateway for local LLMs via Ollama",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────────
origins = [o.strip() for o in settings.cors_origins.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request size limit ───────────────────────────────────────────────
@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    """Reject requests exceeding the configured size limit."""
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > settings.max_request_size:
        return JSONResponse(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            content={"detail": f"Request body too large (max {settings.max_request_size} bytes)"},
        )
    return await call_next(request)


# ── Routes ───────────────────────────────────────────────────────────
app.include_router(chat.router)
app.include_router(models.router)
app.include_router(keys.router)
app.include_router(admin_models.router)
app.include_router(logs.router)


# ── Health check ─────────────────────────────────────────────────────
@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Health check endpoint (no auth required)."""
    return {"status": "ok"}


# ── Bootstrap helper: create first admin key ─────────────────────────
@app.post("/setup/admin-key", tags=["setup"], include_in_schema=False)
async def bootstrap_admin_key() -> dict[str, str]:
    """Create the initial admin key. Only works when no keys exist yet."""
    from app.auth import generate_key, hash_key

    db = await get_db()
    rows = await db.execute_fetchall("SELECT COUNT(*) FROM api_keys")
    if rows[0][0] > 0:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "Keys already exist. Use an admin key to create more."},
        )

    raw_key = generate_key()
    hashed = hash_key(raw_key)
    await db.execute(
        "INSERT INTO api_keys (key_hash, key_prefix, name, role, rate_limit) VALUES (?, ?, ?, ?, ?)",
        (hashed, raw_key[:8], "bootstrap-admin", "admin", settings.rate_limit_rpm),
    )
    await db.commit()
    return {"key": raw_key, "message": "Admin key created. Store it securely — it won't be shown again."}
