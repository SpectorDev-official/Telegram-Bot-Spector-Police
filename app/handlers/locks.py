"""Main locks, media locks, warnings, and temporary media callback handlers."""

from __future__ import annotations

from aiogram import Bot, F, Router, types
from aiogram.utils.markdown import hlink

from app.config import Settings
from app.constants import LOCK_ACTIONS, MIN_TEMP_MEDIA_DURATION, MIN_WARNINGS, WARNING_ACTIONS
from app.db.repositories.groups import (
    get_group_locks,
    get_temp_media_settings,
    get_warning_settings,
    set_group_lock,
    set_temp_media_setting,
    set_warning_settings,
)
from app.keyboards.locks import (
    generate_locks_keyboard,
    generate_media_locks_keyboard,
    generate_temp_media_keyboard,
    generate_warnings_keyboard,
)
from app.utils.panel_helpers import reset_panel_timer, safe_edit_reply_markup, safe_edit_text
from app.utils.permissions import check_admin_permission, verify_panel_callback

router = Router(name="locks")


async def _refresh_timer(chat_id: int, message_id: int, owner_id: int) -> None:
    await reset_panel_timer(chat_id, message_id, owner_id=owner_id)


@router.callback_query(F.data.startswith("locks_page:"))
async def handle_locks_page_callback(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    try:
        page_index, owner_id = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return

    chat_id = callback.message.chat.id
    if page_index == 4:
        keyboard = await generate_warnings_keyboard(chat_id, owner_id)
        title = "صفحه پنجم"
    else:
        keyboard = await generate_locks_keyboard(chat_id, owner_id, page_index)
        page_titles = ["اول", "دوم", "سوم", "چهارم"]
        title = f"صفحه {page_titles[page_index]}"

    await safe_edit_text(
        callback.message,
        f"• وضعیت قفل های اصلی :\n─┅━ {hlink(title, f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=keyboard,
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("media_locks_page:"))
async def handle_media_locks_page_callback(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    try:
        page_index, owner_id = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return

    keyboard = await generate_media_locks_keyboard(callback.message.chat.id, owner_id, page_index)
    title = f"صفحه {['اول', 'دوم'][page_index]}"
    await safe_edit_text(
        callback.message,
        f"• وضعیت قفل های رسانه :\n─┅━ {hlink(title, f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=keyboard,
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("set_lock:"))
async def handle_set_lock_callback(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 4, 2, _refresh_timer)
    if not parts:
        return
    try:
        lock_key, owner_id, page_index = parts[1], int(parts[2]), int(parts[3])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return

    chat_id = callback.message.chat.id
    group_locks = await get_group_locks(chat_id)
    new_status = (group_locks.get(lock_key, 0) + 1) % len(LOCK_ACTIONS)
    await set_group_lock(chat_id, lock_key, new_status)
    keyboard = await generate_locks_keyboard(chat_id, owner_id, page_index)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer(f"وضعیت به {LOCK_ACTIONS[new_status]} تغییر کرد")


@router.callback_query(F.data.startswith("set_media_lock:"))
async def handle_set_media_lock_callback(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 4, 2, _refresh_timer)
    if not parts:
        return
    try:
        lock_key, owner_id, page_index = parts[1], int(parts[2]), int(parts[3])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return

    chat_id = callback.message.chat.id
    group_locks = await get_group_locks(chat_id)
    new_status = (group_locks.get(lock_key, 0) + 1) % len(LOCK_ACTIONS)
    await set_group_lock(chat_id, lock_key, new_status)
    keyboard = await generate_media_locks_keyboard(chat_id, owner_id, page_index)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer(f"وضعیت به {LOCK_ACTIONS[new_status]} تغییر کرد")


@router.callback_query(F.data.startswith("warn_action:"))
async def handle_warn_action_callback(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    _, current_idx = await get_warning_settings(chat_id)
    new_idx = (current_idx + 1) % len(WARNING_ACTIONS)
    await set_warning_settings(chat_id, warning_action=new_idx)
    keyboard = await generate_warnings_keyboard(chat_id, owner_id)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer(f"مجازات اخطار به {WARNING_ACTIONS[new_idx]} تغییر کرد")


@router.callback_query(F.data.startswith("warn_count:"))
async def handle_warn_count_callback(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    try:
        amount, owner_id = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return

    chat_id = callback.message.chat.id
    current_max, _ = await get_warning_settings(chat_id)
    new_max = current_max + amount
    if new_max < MIN_WARNINGS:
        await callback.answer(f"حداقل تعداد اخطار باید {MIN_WARNINGS} باشد.", show_alert=True)
        return
    await set_warning_settings(chat_id, max_warnings=new_max)
    keyboard = await generate_warnings_keyboard(chat_id, owner_id)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()


@router.callback_query(F.data.startswith("temp_media_panel:"))
async def handle_temp_media_panel(
    callback: types.CallbackQuery, bot: Bot, settings: Settings
) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    if not await check_admin_permission(
        bot, chat_id, callback.from_user.id, "can_manage_locks", settings.sudo_users
    ):
        await callback.answer("شما دسترسی به مدیریت قفل ها را ندارید.", show_alert=True)
        return
    keyboard = await generate_temp_media_keyboard(chat_id, owner_id)
    await safe_edit_text(
        callback.message,
        f"⑆ بخش مورد نظر را انتخاب کنید :\n─┅━ {hlink('تنظیمات رسانه موقت', f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=keyboard,
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("toggle_temp_media:"))
async def handle_toggle_temp_media(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    media_key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    all_settings = await get_temp_media_settings(chat_id)
    cur = all_settings.get(media_key, {"is_enabled": False, "duration_minutes": 1})
    await set_temp_media_setting(chat_id, media_key, not cur["is_enabled"], cur["duration_minutes"])
    keyboard = await generate_temp_media_keyboard(chat_id, owner_id)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()


@router.callback_query(F.data.startswith("change_temp_time:"))
async def handle_change_temp_media_time(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 4, -1, _refresh_timer)
    if not parts:
        return
    try:
        media_key, amount, owner_id = parts[1], int(parts[2]), int(parts[3])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return
    chat_id = callback.message.chat.id
    all_settings = await get_temp_media_settings(chat_id)
    cur = all_settings.get(media_key, {"is_enabled": False, "duration_minutes": 1})
    new_duration = cur["duration_minutes"] + amount
    if new_duration < MIN_TEMP_MEDIA_DURATION:
        await callback.answer(
            f"حداقل زمان باید {MIN_TEMP_MEDIA_DURATION} دقیقه باشد.", show_alert=True
        )
        return
    await set_temp_media_setting(chat_id, media_key, cur["is_enabled"], new_duration)
    keyboard = await generate_temp_media_keyboard(chat_id, owner_id)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()
