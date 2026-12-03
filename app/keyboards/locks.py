"""Main locks, media locks, warnings, and temporary media keyboards."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.constants import (
    LOCK_ACTIONS,
    LOCKS_PAGES,
    MEDIA_LOCKS_PAGES,
    TEMP_MEDIA_PAGES,
    TEMP_MEDIA_TYPES,
    WARNING_ACTIONS,
)
from app.db.repositories.groups import (
    get_group_locks,
    get_temp_media_settings,
    get_warning_settings,
)


async def generate_locks_keyboard(
    chat_id: int, owner_id: int, page_index: int
) -> InlineKeyboardMarkup:
    group_locks = await get_group_locks(chat_id)
    rows: list[list[InlineKeyboardButton]] = []
    for lock in LOCKS_PAGES[page_index]:
        status_index = group_locks.get(lock["key"], 0)
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"⁺ {lock['name']} : {LOCK_ACTIONS[status_index]}",
                    callback_data=f"set_lock:{lock['key']}:{owner_id}:{page_index}",
                )
            ]
        )

    nav: list[InlineKeyboardButton] = []
    if page_index > 0:
        nav.append(
            InlineKeyboardButton(
                text="صفحه ی قبل →", callback_data=f"locks_page:{page_index - 1}:{owner_id}"
            )
        )
    if page_index < len(LOCKS_PAGES) - 1:
        nav.append(
            InlineKeyboardButton(
                text="← صفحه ی بعد", callback_data=f"locks_page:{page_index + 1}:{owner_id}"
            )
        )
    if nav:
        rows.append(nav)
    rows.append(
        [InlineKeyboardButton(text="• بازگشت به تنظیمات", callback_data=f"panel_settings:{owner_id}")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def generate_media_locks_keyboard(
    chat_id: int, owner_id: int, page_index: int
) -> InlineKeyboardMarkup:
    group_locks = await get_group_locks(chat_id)
    rows: list[list[InlineKeyboardButton]] = []
    if page_index == 0:
        rows.append(
            [
                InlineKeyboardButton(
                    text="• تنظیمات رسانه موقت", callback_data=f"temp_media_panel:{owner_id}"
                )
            ]
        )
    for lock in MEDIA_LOCKS_PAGES[page_index]:
        status_index = group_locks.get(lock["key"], 0)
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"⁺ {lock['name']} : {LOCK_ACTIONS[status_index]}",
                    callback_data=f"set_media_lock:{lock['key']}:{owner_id}:{page_index}",
                )
            ]
        )

    nav: list[InlineKeyboardButton] = []
    if page_index > 0:
        nav.append(
            InlineKeyboardButton(
                text="صفحه ی قبل →", callback_data=f"media_locks_page:{page_index - 1}:{owner_id}"
            )
        )
    if page_index < len(MEDIA_LOCKS_PAGES) - 1:
        nav.append(
            InlineKeyboardButton(
                text="← صفحه ی بعد", callback_data=f"media_locks_page:{page_index + 1}:{owner_id}"
            )
        )
    if nav:
        rows.append(nav)
    rows.append(
        [InlineKeyboardButton(text="• بازگشت به تنظیمات", callback_data=f"panel_settings:{owner_id}")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def generate_warnings_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    max_warn, warn_action_idx = await get_warning_settings(chat_id)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• مجازات اخطار : {WARNING_ACTIONS[warn_action_idx]}",
                    callback_data=f"warn_action:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text=f"• حداکثر اخطار : {max_warn}", callback_data="noop")],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"warn_count:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"warn_count:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"warn_count:+1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"warn_count:+5:{owner_id}"),
            ],
            [InlineKeyboardButton(text="صفحه ی قبل →", callback_data=f"locks_page:3:{owner_id}")],
            [InlineKeyboardButton(text="• بازگشت به تنظیمات", callback_data=f"panel_settings:{owner_id}")],
        ]
    )


async def generate_temp_media_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_temp_media_settings(chat_id)
    rows: list[list[InlineKeyboardButton]] = []
    for media_key in TEMP_MEDIA_PAGES[0]:
        media_name = TEMP_MEDIA_TYPES[media_key]["name"]
        media_setting = settings.get(media_key, {"is_enabled": False, "duration_minutes": 1})
        status_text = "✓" if media_setting["is_enabled"] else "✘"
        duration = media_setting["duration_minutes"]
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"• {media_name} موقت : {status_text}",
                    callback_data=f"toggle_temp_media:{media_key}:{owner_id}",
                )
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"• زمان {media_name} موقت : {duration} دقیقه",
                    callback_data="noop",
                )
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_temp_time:{media_key}:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_temp_time:{media_key}:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_temp_time:{media_key}:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_temp_time:{media_key}:5:{owner_id}"),
            ]
        )
    rows.append(
        [InlineKeyboardButton(text="• بازگشت به قفل های رسانه", callback_data=f"panel_media_locks:{owner_id}")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
