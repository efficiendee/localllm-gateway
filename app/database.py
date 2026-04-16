"""SQLite database setup and table creation."""

import aiosqlite

from app.config import settings

_db: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    """Return the shared database connection, creating tables on first call."""
    global _db
    if _db is None:
        _db = await aiosqlite.connect(settings.database_path)
        _db.row_factory = aiosqlite.Row
        await _db.execute("PRAGMA journal_mode=WAL")
        await _db.execute("PRAGMA foreign_keys=ON")
        await _create_tables(_db)
    return _db


async def _create_tables(db: aiosqlite.Connection) -> None:
    await db.executescript(
        """
        CREATE TABLE IF NOT EXISTS api_keys (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            key_hash    TEXT    NOT NULL UNIQUE,
            key_prefix  TEXT    NOT NULL,
            name        TEXT    NOT NULL,
            role        TEXT    NOT NULL CHECK(role IN ('admin','user')),
            rate_limit  INTEGER NOT NULL DEFAULT 60,
            expires_at  TEXT,
            revoked     INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS request_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            key_id      INTEGER NOT NULL,
            method      TEXT    NOT NULL,
            path        TEXT    NOT NULL,
            status_code INTEGER,
            model       TEXT,
            tokens_in   INTEGER,
            tokens_out  INTEGER,
            duration_ms REAL,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (key_id) REFERENCES api_keys(id)
        );

        CREATE INDEX IF NOT EXISTS idx_logs_created ON request_logs(created_at);
        CREATE INDEX IF NOT EXISTS idx_logs_key     ON request_logs(key_id);
        """
    )


async def close_db() -> None:
    global _db
    if _db is not None:
        await _db.close()
        _db = None
