"""Group registration, locks, warnings, temp media, permissions, timers, and bot config."""

from __future__ import annotations

from datetime import datetime, timezone

import aiomysql

from app.db.pool import acquire_conn, validate_column

_ADMIN_PERM_KEYS = frozenset(
    {"can_use_commands", "can_access_panel", "can_manage_locks", "can_manage_group_mode"}
)


async def is_group_registered(group_id: int) -> bool:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT group_id FROM groups WHERE group_id = %s", (group_id,))
            return await cur.fetchone() is not None


async def add_group(group_id: int) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute("INSERT IGNORE INTO groups (group_id) VALUES (%s)", (group_id,))


async def get_group_stats(group_id: int) -> dict:
    """Return quick group summary stats for the Management panel."""
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT COUNT(*) FROM group_locks WHERE group_id = %s AND status_index > 0",
                (group_id,),
            )
            active_locks = (await cur.fetchone())[0]
            await cur.execute(
                "SELECT COUNT(*) FROM user_warnings WHERE group_id = %s AND warnings_count > 0",
                (group_id,),
            )
            warned_users = (await cur.fetchone())[0]
            await cur.execute(
                "SELECT max_warnings, warning_action FROM groups WHERE group_id = %s",
                (group_id,),
            )
            row = await cur.fetchone()
    max_warnings, warning_action = row if row else (3, 1)
    return {
        "active_locks": active_locks,
        "warned_users": warned_users,
        "max_warnings": max_warnings,
        "warning_action": warning_action,
    }


async def get_group_locks(group_id: int) -> dict[str, int]:
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT lock_key, status_index FROM group_locks WHERE group_id = %s",
                (group_id,),
            )
            rows = await cur.fetchall()
    return {row["lock_key"]: row["status_index"] for row in rows}


async def set_group_lock(group_id: int, lock_key: str, status_index: int) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO group_locks (group_id, lock_key, status_index) VALUES (%s, %s, %s) "
                "ON DUPLICATE KEY UPDATE status_index = VALUES(status_index)",
                (group_id, lock_key, status_index),
            )


async def get_warning_settings(group_id: int) -> tuple[int, int]:
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT max_warnings, warning_action FROM groups WHERE group_id = %s",
                (group_id,),
            )
            result = await cur.fetchone()
    if result:
        return result["max_warnings"], result["warning_action"]
    return 3, 1


async def set_warning_settings(
    group_id: int, max_warnings: int | None = None, warning_action: int | None = None
) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            if max_warnings is not None:
                await cur.execute(
                    "UPDATE groups SET max_warnings = %s WHERE group_id = %s",
                    (max_warnings, group_id),
                )
            if warning_action is not None:
                await cur.execute(
                    "UPDATE groups SET warning_action = %s WHERE group_id = %s",
                    (warning_action, group_id),
                )


async def add_user_warning(group_id: int, user_id: int) -> int:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO user_warnings (group_id, user_id, warnings_count) VALUES (%s, %s, 1) "
                "ON DUPLICATE KEY UPDATE warnings_count = warnings_count + 1",
                (group_id, user_id),
            )
            await cur.execute(
                "SELECT warnings_count FROM user_warnings WHERE group_id = %s AND user_id = %s",
                (group_id, user_id),
            )
            result = await cur.fetchone()
    return result[0]


async def reset_user_warnings(group_id: int, user_id: int) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE user_warnings SET warnings_count = 0 WHERE group_id = %s AND user_id = %s",
                (group_id, user_id),
            )


async def get_temp_media_settings(group_id: int) -> dict[str, dict]:
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT media_type, is_enabled, duration_minutes FROM temp_media_settings WHERE group_id = %s",
                (group_id,),
            )
            rows = await cur.fetchall()
    return {
        row["media_type"]: {
            "is_enabled": bool(row["is_enabled"]),
            "duration_minutes": row["duration_minutes"],
        }
        for row in rows
    }


async def set_temp_media_setting(
    group_id: int, media_type: str, is_enabled: bool, duration_minutes: int
) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO temp_media_settings (group_id, media_type, is_enabled, duration_minutes) "
                "VALUES (%s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE is_enabled = VALUES(is_enabled), duration_minutes = VALUES(duration_minutes)",
                (group_id, media_type, is_enabled, duration_minutes),
            )


async def get_admin_permissions(group_id: int, admin_id: int) -> dict[str, bool]:
    defaults = {k: True for k in _ADMIN_PERM_KEYS}
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT * FROM admin_permissions WHERE group_id = %s AND admin_id = %s",
                (group_id, admin_id),
            )
            row = await cur.fetchone()
    if not row:
        return defaults
    for key in _ADMIN_PERM_KEYS:
        if key in row and row[key] is not None:
            defaults[key] = bool(row[key])
    return defaults


async def set_admin_permission(
    group_id: int, admin_id: int, perm_key: str, value: bool
) -> None:
    col = validate_column(perm_key, _ADMIN_PERM_KEYS)
    sql = (
        f"INSERT INTO admin_permissions (group_id, admin_id, `{col}`) VALUES (%s, %s, %s) "
        f"ON DUPLICATE KEY UPDATE `{col}` = VALUES(`{col}`)"
    )
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, (group_id, admin_id, value))


async def revoke_all_admin_permissions(group_id: int, admin_id: int) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO admin_permissions (group_id, admin_id, can_use_commands, can_access_panel, "
                "can_manage_locks, can_manage_group_mode) VALUES (%s, %s, FALSE, FALSE, FALSE, FALSE) "
                "ON DUPLICATE KEY UPDATE can_use_commands=FALSE, can_access_panel=FALSE, "
                "can_manage_locks=FALSE, can_manage_group_mode=FALSE",
                (group_id, admin_id),
            )


async def add_or_update_panel_timer(chat_id: int, message_id: int, close_at: datetime) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO panel_timers (chat_id, message_id, close_at) VALUES (%s, %s, %s) "
                "ON DUPLICATE KEY UPDATE close_at = VALUES(close_at)",
                (chat_id, message_id, close_at),
            )


async def remove_panel_timer(chat_id: int, message_id: int) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "DELETE FROM panel_timers WHERE chat_id = %s AND message_id = %s",
                (chat_id, message_id),
            )


async def get_expired_panels() -> list[tuple[int, int]]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT chat_id, message_id FROM panel_timers WHERE close_at <= %s", (now,)
            )
            rows = await cur.fetchall()
    return [(row[0], row[1]) for row in rows]


async def set_bot_config(key: str, value) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO bot_config (`key`, `value`) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE `value` = VALUES(`value`)",
                (key, str(value)),
            )


async def get_bot_config(key: str) -> str | None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT `value` FROM bot_config WHERE `key` = %s", (key,))
            row = await cur.fetchone()
    return row[0] if row else None
