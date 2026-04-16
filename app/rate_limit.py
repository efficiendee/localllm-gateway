"""Sliding-window rate limiter per API key (in-memory)."""

import time
from collections import defaultdict

from fastapi import HTTPException, status

from app.auth import APIKey

_windows: dict[int, list[float]] = defaultdict(list)


def check_rate_limit(key: APIKey) -> None:
    """Raise 429 if the key has exceeded its per-minute request limit."""
    now = time.monotonic()
    window = _windows[key.id]

    # Prune timestamps older than 60 seconds
    cutoff = now - 60.0
    _windows[key.id] = window = [t for t in window if t > cutoff]

    if len(window) >= key.rate_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded ({key.rate_limit} req/min)",
            headers={"Retry-After": "60"},
        )

    window.append(now)
