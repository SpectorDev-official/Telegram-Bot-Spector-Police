"""Moderation settings repository: deletion, spam, flood, strict mode, anti-betrayal, anti-theft, tabchi, limit."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import aiomysql

from app.db.pool import acquire_conn, fetch_group_settings, upsert_group_setting

_DELETION_KEYS = frozenset(
    {"auto_delete_bot_msgs", "bot_msgs_delete_delay", "delete_service_msgs", "mute_spam_notifications"}
)
_SPAM_KEYS = frozenset({"is_enabled", "max_violations", "punishment_action"})
_FLOOD_KEYS = frozenset({"is_enabled", "max_messages", "time_window_seconds", "punishment_action"})
_STRICT_KEYS = frozenset(
    {"is_enabled", "punishment_action", "mute_duration_seconds", "auto_delete_notification", "notification_delete_delay"}
)
_AB_KEYS = frozenset({"is_enabled", "mode", "timeframe_minutes", "sensitivity"})
_AT_KEYS = frozenset({"is_enabled", "announce_in_group"})
_TABCHI_KEYS = frozenset({"is_enabled", "mode", "punishment_action", "delete_notification_delay"})
_LIMIT_KEYS = frozenset({"is_enabled", "limit_target", "message_limit", "timeframe_seconds"})


async def get_deletion_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "group_deletion_settings",
        group_id,
        {
            "auto_delete_bot_msgs": False,
            "bot_msgs_delete_delay": 60,
            "delete_service_msgs": False,
            "mute_spam_notifications": False,
        },
        bool_keys=("auto_delete_bot_msgs", "delete_service_msgs", "mute_spam_notifications"),
    )


async def set_deletion_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("group_deletion_settings", group_id, key, value, _DELETION_KEYS)


async def get_spam_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "spam_settings",
        group_id,
        {"is_enabled": False, "max_violations": 4, "punishment_action": 0},
        bool_keys=("is_enabled",),
    )


async def set_spam_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("spam_settings", group_id, key, value, _SPAM_KEYS)


async def increment_spam_violation(group_id: int, user_id: int, lock_key: str) -> tuple[int, int]:
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT violation_count, last_violation_time FROM user_spam_violations "
                "WHERE group_id = %s AND user_id = %s AND lock_key = %s",
                (group_id, user_id, lock_key),
            )
            result = await cur.fetchone()
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            before = 0
            new_count = 1
            if result:
                before = result["violation_count"]
                last_time = result["last_violation_time"]
                if last_time and (now - last_time) < timedelta(minutes=5):
                    new_count = before + 1
            await cur.execute(
                "INSERT INTO user_spam_violations (group_id, user_id, lock_key, violation_count, last_violation_time) "
                "VALUES (%s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE "
                "violation_count = VALUES(violation_count), last_violation_time = VALUES(last_violation_time)",
                (group_id, user_id, lock_key, new_count, now),
            )
            return before, new_count


async def reset_spam_violations(group_id: int, user_id: int, lock_key: str) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE user_spam_violations SET violation_count = 0 WHERE group_id = %s AND user_id = %s AND lock_key = %s",
                (group_id, user_id, lock_key),
            )


async def get_flood_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "flood_settings",
        group_id,
        {"is_enabled": False, "max_messages": 5, "time_window_seconds": 5, "punishment_action": 0},
        bool_keys=("is_enabled",),
    )


async def set_flood_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("flood_settings", group_id, key, value, _FLOOD_KEYS)


async def get_strict_mode_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "strict_mode_settings",
        group_id,
        {
            "is_enabled": False,
            "punishment_action": 0,
            "mute_duration_seconds": 3600,
            "auto_delete_notification": False,
            "notification_delete_delay": 60,
        },
        bool_keys=("is_enabled", "auto_delete_notification"),
    )


async def set_strict_mode_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("strict_mode_settings", group_id, key, value, _STRICT_KEYS)


async def get_anti_betrayal_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "anti_betrayal_settings",
        group_id,
        {"is_enabled": False, "mode": 0, "timeframe_minutes": 2, "sensitivity": 8},
        bool_keys=("is_enabled",),
    )


async def set_anti_betrayal_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("anti_betrayal_settings", group_id, key, value, _AB_KEYS)


async def get_anti_theft_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "anti_theft_settings",
        group_id,
        {"is_enabled": False, "announce_in_group": True},
        bool_keys=("is_enabled", "announce_in_group"),
    )


async def set_anti_theft_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("anti_theft_settings", group_id, key, value, _AT_KEYS)


async def get_tabchi_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "tabchi_settings",
        group_id,
        {"is_enabled": False, "mode": 0, "punishment_action": 1, "delete_notification_delay": 60},
        bool_keys=("is_enabled",),
    )


async def set_tabchi_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("tabchi_settings", group_id, key, value, _TABCHI_KEYS)


async def get_all_active_tabchi_groups() -> list[int]:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT group_id FROM tabchi_settings WHERE is_enabled = TRUE")
            rows = await cur.fetchall()
    return [row[0] for row in rows]


async def add_global_tabchi(user_id: int, reason: str) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO global_tabchi_users (user_id, reason) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE reason = VALUES(reason)",
                (user_id, reason),
            )


async def is_global_tabchi(user_id: int) -> bool:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT user_id FROM global_tabchi_users WHERE user_id = %s", (user_id,))
            return await cur.fetchone() is not None


async def get_limit_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "limit_settings",
        group_id,
        {"is_enabled": False, "limit_target": 0, "message_limit": 5, "timeframe_seconds": 86400},
        bool_keys=("is_enabled",),
    )


async def set_limit_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("limit_settings", group_id, key, value, _LIMIT_KEYS)
