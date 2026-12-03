"""Automation & membership repository: cleanup, auto-lock, auto-post, forced join/add, welcome, verification."""

from __future__ import annotations

from datetime import date

import aiomysql

from app.db.pool import (
    acquire_conn,
    fetch_group_settings,
    upsert_group_setting,
    validate_slot,
)

_AC_KEYS = frozenset({"is_enabled", *(f"schedule_{i}" for i in range(1, 6))})
_AL_KEYS = frozenset({"is_enabled", "is_locked", "absolute_mute", "lock_time", "unlock_time"})
_AP_KEYS = frozenset(
    {"is_enabled", *(f"schedule_{i}" for i in range(1, 6)), *(f"post_ref_{i}" for i in range(1, 6))}
)
_FJ_KEYS = frozenset(
    {"is_enabled", "join_target_mode", "target_channel_id", "message_mode", "custom_message", "delete_delay_seconds"}
)
_FA_KEYS = frozenset(
    {"is_enabled", "target_users_mode", "add_count", "message_mode", "custom_message", "delete_delay_seconds"}
)
_WELCOME_KEYS = frozenset(
    {"is_enabled", "message_mode", "custom_message", "auto_delete", "delete_delay_seconds", "media_type", "media_file_id"}
)
_VERIFY_KEYS = frozenset({"is_enabled", "verification_mode", "captcha_delete_delay"})


async def get_auto_cleanup_settings(group_id: int) -> dict:
    defaults = {"is_enabled": False}
    for i in range(1, 6):
        defaults[f"schedule_{i}"] = None
        defaults[f"last_run_{i}"] = None
    return await fetch_group_settings("auto_cleanup_settings", group_id, defaults, bool_keys=("is_enabled",))


async def set_auto_cleanup_setting(group_id: int, key: str, value) -> None:
    if value is None and key.startswith("schedule_"):
        num = validate_slot(key.split("_")[1])
        async with acquire_conn() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    f"UPDATE auto_cleanup_settings SET schedule_{num} = NULL, last_run_{num} = NULL WHERE group_id = %s",
                    (group_id,),
                )
        return
    await upsert_group_setting("auto_cleanup_settings", group_id, key, value, _AC_KEYS)


async def get_all_active_schedules_with_last_run() -> list[dict]:
    schedules: list[dict] = []
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("SELECT * FROM auto_cleanup_settings WHERE is_enabled = TRUE")
            rows = await cur.fetchall()
    for row in rows:
        for i in range(1, 6):
            if row.get(f"schedule_{i}"):
                schedules.append(
                    {
                        "group_id": row["group_id"],
                        "time": row[f"schedule_{i}"],
                        "schedule_num": i,
                        "last_run": row[f"last_run_{i}"],
                    }
                )
    return schedules


async def update_cleanup_last_run(group_id: int, schedule_num: int, run_date: date) -> None:
    slot = validate_slot(schedule_num)
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                f"UPDATE auto_cleanup_settings SET `last_run_{slot}` = %s WHERE group_id = %s",
                (run_date, group_id),
            )


async def get_auto_lock_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "auto_lock_settings",
        group_id,
        {
            "is_enabled": False,
            "is_locked": False,
            "absolute_mute": False,
            "lock_time": None,
            "unlock_time": None,
        },
        bool_keys=("is_enabled", "is_locked", "absolute_mute"),
    )


async def set_auto_lock_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("auto_lock_settings", group_id, key, value, _AL_KEYS)


async def get_all_active_lock_schedules() -> list[dict]:
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT group_id, is_locked, lock_time, unlock_time FROM auto_lock_settings WHERE is_enabled = TRUE"
            )
            rows = await cur.fetchall()
    for row in rows:
        row["is_locked"] = bool(row["is_locked"])
    return rows


async def get_auto_post_settings(group_id: int) -> dict:
    defaults = {"is_enabled": False}
    for i in range(1, 6):
        defaults[f"schedule_{i}"] = None
        defaults[f"post_ref_{i}"] = None
        defaults[f"last_run_{i}"] = None
    return await fetch_group_settings("auto_post_settings", group_id, defaults, bool_keys=("is_enabled",))


async def set_auto_post_setting(group_id: int, key: str, value) -> None:
    if value is None and (key.startswith("schedule_") or key.startswith("post_ref_")):
        num = validate_slot(key.split("_")[-1])
        async with acquire_conn() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    f"UPDATE auto_post_settings SET schedule_{num} = NULL, post_ref_{num} = NULL, "
                    f"last_run_{num} = NULL WHERE group_id = %s",
                    (group_id,),
                )
        return
    await upsert_group_setting("auto_post_settings", group_id, key, value, _AP_KEYS)


async def get_all_active_post_schedules() -> list[dict]:
    schedules: list[dict] = []
    async with acquire_conn() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("SELECT * FROM auto_post_settings WHERE is_enabled = TRUE")
            rows = await cur.fetchall()
    for row in rows:
        for i in range(1, 6):
            if row.get(f"schedule_{i}") and row.get(f"post_ref_{i}"):
                schedules.append(
                    {
                        "group_id": row["group_id"],
                        "time": row[f"schedule_{i}"],
                        "post_ref": row[f"post_ref_{i}"],
                        "schedule_num": i,
                        "last_run": row[f"last_run_{i}"],
                    }
                )
    return schedules


async def update_post_last_run(group_id: int, schedule_num: int, run_date: date) -> None:
    slot = validate_slot(schedule_num)
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                f"UPDATE auto_post_settings SET `last_run_{slot}` = %s WHERE group_id = %s",
                (run_date, group_id),
            )


async def get_forced_join_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "forced_join_settings",
        group_id,
        {
            "is_enabled": False,
            "join_target_mode": 0,
            "target_channel_id": None,
            "message_mode": 0,
            "custom_message": None,
            "delete_delay_seconds": 15,
        },
        bool_keys=("is_enabled",),
    )


async def set_forced_join_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("forced_join_settings", group_id, key, value, _FJ_KEYS)


async def get_forced_add_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "forced_add_settings",
        group_id,
        {
            "is_enabled": False,
            "target_users_mode": 0,
            "add_count": 3,
            "message_mode": 0,
            "custom_message": None,
            "delete_delay_seconds": 30,
        },
        bool_keys=("is_enabled",),
    )


async def set_forced_add_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("forced_add_settings", group_id, key, value, _FA_KEYS)


async def get_user_add_count(group_id: int, user_id: int) -> int:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT added_count FROM user_adds WHERE group_id = %s AND user_id = %s",
                (group_id, user_id),
            )
            result = await cur.fetchone()
    return result[0] if result else 0


async def increment_user_add_count(group_id: int, user_id: int, amount: int = 1) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT INTO user_adds (group_id, user_id, added_count) VALUES (%s, %s, %s) "
                "ON DUPLICATE KEY UPDATE added_count = added_count + VALUES(added_count)",
                (group_id, user_id, amount),
            )


async def mark_new_group_member(group_id: int, user_id: int) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT IGNORE INTO group_new_members (group_id, user_id) VALUES (%s, %s)",
                (group_id, user_id),
            )


async def is_new_group_member(group_id: int, user_id: int) -> bool:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT user_id FROM group_new_members WHERE group_id = %s AND user_id = %s",
                (group_id, user_id),
            )
            return await cur.fetchone() is not None


async def get_welcome_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "welcome_settings",
        group_id,
        {
            "is_enabled": False,
            "message_mode": 0,
            "custom_message": None,
            "auto_delete": False,
            "delete_delay_seconds": 60,
            "media_type": None,
            "media_file_id": None,
        },
        bool_keys=("is_enabled", "auto_delete"),
    )


async def set_welcome_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("welcome_settings", group_id, key, value, _WELCOME_KEYS)


async def get_member_verification_settings(group_id: int) -> dict:
    return await fetch_group_settings(
        "member_verification_settings",
        group_id,
        {"is_enabled": False, "verification_mode": 0, "captcha_delete_delay": 120},
        bool_keys=("is_enabled",),
    )


async def set_member_verification_setting(group_id: int, key: str, value) -> None:
    await upsert_group_setting("member_verification_settings", group_id, key, value, _VERIFY_KEYS)


async def is_user_verified(group_id: int, user_id: int) -> bool:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT user_id FROM verified_users WHERE group_id = %s AND user_id = %s",
                (group_id, user_id),
            )
            return await cur.fetchone() is not None


async def add_verified_user(group_id: int, user_id: int) -> None:
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT IGNORE INTO verified_users (group_id, user_id) VALUES (%s, %s)",
                (group_id, user_id),
            )
