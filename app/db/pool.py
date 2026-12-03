"""Database connection pool and parameterized repository primitives."""

from __future__ import annotations

from collections.abc import Iterable
from contextlib import asynccontextmanager

import aiomysql

from app.config import Settings

_pool: aiomysql.Pool | None = None


async def create_pool(settings: Settings) -> aiomysql.Pool:
    """Create the global MySQL connection pool."""
    global _pool
    _pool = await aiomysql.create_pool(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_pass,
        db=settings.db_name,
        autocommit=True,
    )
    return _pool


async def close_pool() -> None:
    """Gracefully close the database pool on shutdown."""
    global _pool
    if _pool is not None:
        _pool.close()
        await _pool.wait_closed()
        _pool = None


@asynccontextmanager
async def acquire_conn():
    """Yield an active connection from the initialized pool."""
    if _pool is None:
        raise RuntimeError("Database pool has not been initialized.")
    async with _pool.acquire() as conn:
        yield conn


def validate_column(key: str, allowed: frozenset[str] | None = None) -> str:
    """Validate SQL column identifier against strict character rules and optional allowlist."""
    key_str = str(key)
    if not key_str.replace("_", "").isalnum():
        raise ValueError(f"Invalid SQL column key: {key!r}")
    if allowed is not None and key_str not in allowed:
        raise ValueError(f"Unsupported SQL column key {key_str!r}")
    return key_str


def validate_slot(slot_num: int | str) -> int:
    """Validate 1..5 schedule slot numbers safely for dynamic slot columns."""
    num = int(slot_num)
    if num not in (1, 2, 3, 4, 5):
        raise ValueError(f"Invalid schedule slot number: {slot_num!r}")
    return num


async def fetch_group_settings(
    table: str,
    group_id: int,
    defaults: dict,
    bool_keys: Iterable[str] = (),
) -> dict:
    """Fetch a single-row-per-group settings dict merged over safe defaults."""
    merged = dict(defaults)
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(f"SELECT * FROM `{table}` WHERE group_id = %s", (group_id,))
            row = await cur.fetchone()
    if not row:
        return merged

    bool_set = set(bool_keys)
    for key in merged:
        if key in row and row[key] is not None:
            merged[key] = bool(row[key]) if key in bool_set else row[key]
    return merged


async def upsert_group_setting(
    table: str,
    group_id: int,
    key: str,
    value,
    allowed_keys: frozenset[str],
) -> None:
    """Insert or update one validated column for a group-keyed settings table."""
    col = validate_column(key, allowed_keys)
    sql = (
        f"INSERT INTO `{table}` (group_id, `{col}`) VALUES (%s, %s) "
        f"ON DUPLICATE KEY UPDATE `{col}` = VALUES(`{col}`)"
    )
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, (group_id, value))
