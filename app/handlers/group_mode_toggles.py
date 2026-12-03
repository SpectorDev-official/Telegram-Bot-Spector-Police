"""Group Mode navigation (`gm:*`) and non-FSM toggles (anti-theft, betrayal, tabchi, limit, strict, verify, welcome, flood)."""

from __future__ import annotations

from aiogram import F, Router, types
from aiogram.utils.markdown import hlink

from app.constants import (
    AB_MODES,
    FLOOD_PUNISHMENTS,
    LIMIT_TARGETS,
    MIN_AB_SENSITIVITY,
    MIN_AB_TIMEFRAME,
    MIN_CAPTCHA_DELAY,
    MIN_FLOOD_MESSAGES,
    MIN_FLOOD_WINDOW,
    MIN_LIMIT_MESSAGES,
    MIN_LIMIT_TIMEFRAME,
    MIN_STRICT_MUTE_MINUTES,
    MIN_TABCHI_MSG_DELAY,
    MIN_WELCOME_DELAY,
    STRICT_PUNISHMENTS,
    TABCHI_MODES,
    TABCHI_PUNISHMENTS,
    VERIFICATION_MODES,
    WELCOME_MESSAGE_MODES,
)
from app.db.repositories.automation import (
    get_member_verification_settings,
    get_welcome_settings,
    set_member_verification_setting,
    set_welcome_setting,
)
from app.db.repositories.moderation import (
    get_anti_betrayal_settings,
    get_anti_theft_settings,
    get_flood_settings,
    get_limit_settings,
    get_strict_mode_settings,
    get_tabchi_settings,
    set_anti_betrayal_setting,
    set_anti_theft_setting,
    set_flood_setting,
    set_limit_setting,
    set_strict_mode_setting,
    set_tabchi_setting,
)
from app.keyboards.group_mode import (
    generate_anti_betrayal_keyboard,
    generate_anti_theft_keyboard,
    generate_auto_cleanup_keyboard,
    generate_auto_lock_keyboard,
    generate_auto_post_keyboard,
    generate_flood_keyboard,
    generate_forced_add_keyboard,
    generate_forced_join_keyboard,
    generate_limit_keyboard,
    generate_strict_mode_keyboard,
    generate_tabchi_keyboard,
    generate_verification_keyboard,
    generate_welcome_keyboard,
)
from app.keyboards.panel import generate_deletion_panel_keyboard
from app.utils.panel_helpers import reset_panel_timer, safe_edit_reply_markup, safe_edit_text
from app.utils.permissions import verify_panel_callback

router = Router(name="group_mode_toggles")


async def _refresh_timer(chat_id: int, message_id: int, owner_id: int) -> None:
    await reset_panel_timer(chat_id, message_id, owner_id=owner_id)


@router.callback_query(F.data.startswith("gm:"))
async def handle_group_mode_callbacks(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    action, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id

    if action == "spam":
        keyboard = await generate_deletion_panel_keyboard(
            chat_id, owner_id, back_cb=f"panel_group_mode:{owner_id}"
        )
        await safe_edit_text(
            callback.message,
            "تنظیمات ضد اسپم (قفل تکرار) و حذف را اعمال کنید:",
            reply_markup=keyboard,
            parse_mode=None,
            callback=callback,
        )
        await callback.answer()
        return

    screen_map = {
        "betrayal": (
            generate_anti_betrayal_keyboard,
            f"تنظیمات ضد خیانت را وارد کنید:\n─┅━ {hlink('ضد خیانت', f'tg://user?id={owner_id}')} ━┅─",
        ),
        "member_theft": (
            generate_anti_theft_keyboard,
            f"تنظیمات ضد ممبر دزدی را وارد کنید:\n─┅━ {hlink('ضد ممبر دزدی', f'tg://user?id={owner_id}')} ━┅─",
        ),
        "tabchi": (
            generate_tabchi_keyboard,
            f"تنظیمات ضد تبچی را وارد کنید:\n─┅━ {hlink('ضد تبچی', f'tg://user?id={owner_id}')} ━┅─",
        ),
        "auto_clean": (
            generate_auto_cleanup_keyboard,
            "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ پاکسازی خودکار ━┅─",
        ),
        "auto_lock": (
            generate_auto_lock_keyboard,
            f"تنظیمات قفل خودکار را وارد کنید:\n─┅━ {hlink('قفل خودکار', f'tg://user?id={owner_id}')} ━┅─",
        ),
        "auto_post": (
            generate_auto_post_keyboard,
            "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ پست خودکار ━┅─",
        ),
        "force_presence": (
            generate_forced_join_keyboard,
            f"تنظیمات اجبار حضور را وارد کنید:\n─┅━ {hlink('اجبار حضور', f'tg://user?id={owner_id}')} ━┅─",
        ),
        "force_join": (
            generate_forced_add_keyboard,
            "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ اجبار عضویت ━┅─",
        ),
        "limit": (
            generate_limit_keyboard,
            "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ لیمیت ━┅─",
        ),
        "strict_mode": (
            generate_strict_mode_keyboard,
            "• تنظیمات حالت سختگیرانه را اعمال کنید :\n─┅━ سختگیرانه ━┅─",
        ),
        "check_members": (
            generate_verification_keyboard,
            "• تنظیمات بررسی و تایید اعضا را اعمال کنید :\n─┅━ بررسی اعضا ━┅─",
        ),
        "welcome": (
            generate_welcome_keyboard,
            "• تنظیمات پیام خوش آمدگویی را اعمال کنید :\n─┅━ خوش آمدگویی ━┅─",
        ),
        "flood": (
            generate_flood_keyboard,
            "• تنظیمات محافظت در برابر فلود (پیام رگباری) :\n─┅━ فلود ━┅─",
        ),
    }

    entry = screen_map.get(action)
    if not entry:
        await callback.answer(f"بخش ناشناخته ({action}).", show_alert=True)
        return
    kb_builder, title = entry
    keyboard = await kb_builder(chat_id, owner_id)
    await safe_edit_text(callback.message, title, reply_markup=keyboard, callback=callback)
    await callback.answer()


# --- Tabchi ---
@router.callback_query(F.data.startswith("toggle_tabchi_setting:"))
async def handle_toggle_tabchi_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_tabchi_settings(chat_id)
    await set_tabchi_setting(chat_id, key, not cur.get(key, False))
    await safe_edit_reply_markup(
        callback.message, await generate_tabchi_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_tabchi_mode:"))
async def handle_change_tabchi_mode(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_tabchi_settings(chat_id)
    new_mode = (cur["mode"] + 1) % len(TABCHI_MODES)
    await set_tabchi_setting(chat_id, "mode", new_mode)
    await safe_edit_reply_markup(
        callback.message, await generate_tabchi_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"حالت ضد تبچی به {TABCHI_MODES[new_mode]} تغییر یافت")


@router.callback_query(F.data.startswith("change_tabchi_punishment:"))
async def handle_change_tabchi_punishment(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_tabchi_settings(chat_id)
    new_punish = (cur["punishment_action"] + 1) % len(TABCHI_PUNISHMENTS)
    await set_tabchi_setting(chat_id, "punishment_action", new_punish)
    await safe_edit_reply_markup(
        callback.message, await generate_tabchi_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"مجازات تبچی به {TABCHI_PUNISHMENTS[new_punish]} تغییر یافت")


@router.callback_query(F.data.startswith("change_tabchi_delay:"))
async def handle_change_tabchi_delay(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_tabchi_settings(chat_id)
    new_delay = cur.get("delete_notification_delay", 60) + amount
    if new_delay < MIN_TABCHI_MSG_DELAY:
        await callback.answer(f"حداقل زمان حذف باید {MIN_TABCHI_MSG_DELAY} ثانیه باشد.", show_alert=True)
        return
    await set_tabchi_setting(chat_id, "delete_notification_delay", new_delay)
    await safe_edit_reply_markup(
        callback.message, await generate_tabchi_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


# --- Anti-Betrayal ---
@router.callback_query(F.data.startswith("toggle_ab_setting:"))
async def handle_toggle_ab_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_anti_betrayal_settings(chat_id)
    if key == "is_enabled":
        new_val = not cur.get(key, False)
    elif key == "mode":
        new_val = (cur.get(key, 0) + 1) % len(AB_MODES)
    else:
        await callback.answer()
        return
    await set_anti_betrayal_setting(chat_id, key, new_val)
    await safe_edit_reply_markup(
        callback.message, await generate_anti_betrayal_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_ab_time:"))
async def handle_change_ab_time(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_anti_betrayal_settings(chat_id)
    new_time = cur.get("timeframe_minutes", 2) + amount
    if new_time < MIN_AB_TIMEFRAME:
        await callback.answer(f"حداقل زمان باید {MIN_AB_TIMEFRAME} دقیقه باشد.", show_alert=True)
        return
    await set_anti_betrayal_setting(chat_id, "timeframe_minutes", new_time)
    await safe_edit_reply_markup(
        callback.message, await generate_anti_betrayal_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_ab_sensitivity:"))
async def handle_change_ab_sensitivity(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_anti_betrayal_settings(chat_id)
    new_sens = cur.get("sensitivity", 8) + amount
    if new_sens < MIN_AB_SENSITIVITY:
        await callback.answer(f"حداقل حساسیت باید {MIN_AB_SENSITIVITY} باشد.", show_alert=True)
        return
    await set_anti_betrayal_setting(chat_id, "sensitivity", new_sens)
    await safe_edit_reply_markup(
        callback.message, await generate_anti_betrayal_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


# --- Anti-Theft ---
@router.callback_query(F.data.startswith("toggle_at_setting:"))
async def handle_toggle_at_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_anti_theft_settings(chat_id)
    await set_anti_theft_setting(chat_id, key, not cur.get(key, False))
    await safe_edit_reply_markup(
        callback.message, await generate_anti_theft_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


# --- Limit ---
@router.callback_query(F.data.startswith("toggle_limit_setting:"))
async def toggle_limit_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_limit_settings(chat_id)
    if key == "is_enabled":
        new_val = not cur.get(key, False)
    elif key == "limit_target":
        new_val = (cur.get(key, 0) + 1) % len(LIMIT_TARGETS)
    else:
        await callback.answer()
        return
    await set_limit_setting(chat_id, key, new_val)
    await safe_edit_reply_markup(
        callback.message, await generate_limit_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_limit_msg:"))
async def change_limit_messages(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_limit_settings(chat_id)
    new_limit = cur["message_limit"] + amount
    if new_limit < MIN_LIMIT_MESSAGES:
        await callback.answer(f"حداقل تعداد پیام باید {MIN_LIMIT_MESSAGES} باشد.", show_alert=True)
        return
    await set_limit_setting(chat_id, "message_limit", new_limit)
    await safe_edit_reply_markup(
        callback.message, await generate_limit_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_limit_time:"))
async def change_limit_timeframe(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_limit_settings(chat_id)
    new_tf = cur["timeframe_seconds"] + amount
    if new_tf < MIN_LIMIT_TIMEFRAME:
        await callback.answer(
            f"حداقل زمان باید {MIN_LIMIT_TIMEFRAME // 60} دقیقه باشد.", show_alert=True
        )
        return
    await set_limit_setting(chat_id, "timeframe_seconds", new_tf)
    await safe_edit_reply_markup(
        callback.message, await generate_limit_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


# --- Strict Mode ---
@router.callback_query(F.data.startswith("toggle_strict:"))
async def toggle_strict_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_strict_mode_settings(chat_id)
    await set_strict_mode_setting(chat_id, key, not cur.get(key, False))
    await safe_edit_reply_markup(
        callback.message, await generate_strict_mode_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_strict_punish:"))
async def change_strict_punishment(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_strict_mode_settings(chat_id)
    new_idx = (cur["punishment_action"] + 1) % len(STRICT_PUNISHMENTS)
    await set_strict_mode_setting(chat_id, "punishment_action", new_idx)
    await safe_edit_reply_markup(
        callback.message, await generate_strict_mode_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"مجازات سختگیرانه به {STRICT_PUNISHMENTS[new_idx]} تغییر کرد")


@router.callback_query(F.data.startswith("change_strict_mute:"))
async def change_strict_mute(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    delta_mins, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_strict_mode_settings(chat_id)
    new_mins = (cur["mute_duration_seconds"] // 60) + delta_mins
    if new_mins < MIN_STRICT_MUTE_MINUTES:
        await callback.answer(
            f"حداقل مدت سکوت {MIN_STRICT_MUTE_MINUTES} دقیقه است.", show_alert=True
        )
        return
    await set_strict_mode_setting(chat_id, "mute_duration_seconds", new_mins * 60)
    await safe_edit_reply_markup(
        callback.message, await generate_strict_mode_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


# --- Member Verification (Captcha) ---
@router.callback_query(F.data.startswith("toggle_verify:"))
async def toggle_verify_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_member_verification_settings(chat_id)
    await set_member_verification_setting(chat_id, key, not cur.get(key, False))
    await safe_edit_reply_markup(
        callback.message, await generate_verification_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_verify_mode:"))
async def change_verify_mode(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_member_verification_settings(chat_id)
    new_mode = (cur["verification_mode"] + 1) % len(VERIFICATION_MODES)
    await set_member_verification_setting(chat_id, "verification_mode", new_mode)
    await safe_edit_reply_markup(
        callback.message, await generate_verification_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"نوع تایید به {VERIFICATION_MODES[new_mode]} تغییر کرد")


@router.callback_query(F.data.startswith("change_verify_delay:"))
async def change_verify_delay(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_member_verification_settings(chat_id)
    new_delay = cur["captcha_delete_delay"] + amount
    if new_delay < MIN_CAPTCHA_DELAY:
        await callback.answer(f"حداقل زمان حذف {MIN_CAPTCHA_DELAY} ثانیه است.", show_alert=True)
        return
    await set_member_verification_setting(chat_id, "captcha_delete_delay", new_delay)
    await safe_edit_reply_markup(
        callback.message, await generate_verification_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


# --- Welcome ---
@router.callback_query(F.data.startswith("toggle_welcome:"))
async def toggle_welcome_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_welcome_settings(chat_id)
    if key == "message_mode":
        new_val = (cur["message_mode"] + 1) % len(WELCOME_MESSAGE_MODES)
    else:
        new_val = not cur.get(key, False)
    await set_welcome_setting(chat_id, key, new_val)
    await safe_edit_reply_markup(
        callback.message, await generate_welcome_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_welcome_delay:"))
async def change_welcome_delay(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_welcome_settings(chat_id)
    new_delay = cur["delete_delay_seconds"] + amount
    if new_delay < MIN_WELCOME_DELAY:
        await callback.answer(f"حداقل زمان حذف {MIN_WELCOME_DELAY} ثانیه است.", show_alert=True)
        return
    await set_welcome_setting(chat_id, "delete_delay_seconds", new_delay)
    await safe_edit_reply_markup(
        callback.message, await generate_welcome_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


# --- Flood ---
@router.callback_query(F.data.startswith("toggle_flood:"))
async def toggle_flood_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_flood_settings(chat_id)
    await set_flood_setting(chat_id, key, not cur.get(key, False))
    await safe_edit_reply_markup(
        callback.message, await generate_flood_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_flood_punish:"))
async def change_flood_punish(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_flood_settings(chat_id)
    new_idx = (cur["punishment_action"] + 1) % len(FLOOD_PUNISHMENTS)
    await set_flood_setting(chat_id, "punishment_action", new_idx)
    await safe_edit_reply_markup(
        callback.message, await generate_flood_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"مجازات فلود به {FLOOD_PUNISHMENTS[new_idx]} تغییر کرد")


@router.callback_query(F.data.startswith("change_flood_msgs:"))
async def change_flood_msgs(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_flood_settings(chat_id)
    new_max = cur["max_messages"] + amount
    if new_max < MIN_FLOOD_MESSAGES:
        await callback.answer(f"حداقل تعداد پیام رگباری {MIN_FLOOD_MESSAGES} است.", show_alert=True)
        return
    await set_flood_setting(chat_id, "max_messages", new_max)
    await safe_edit_reply_markup(
        callback.message, await generate_flood_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_flood_win:"))
async def change_flood_window(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_flood_settings(chat_id)
    new_win = cur["time_window_seconds"] + amount
    if new_win < MIN_FLOOD_WINDOW:
        await callback.answer(f"حداقل بازه زمانی {MIN_FLOOD_WINDOW} ثانیه است.", show_alert=True)
        return
    await set_flood_setting(chat_id, "time_window_seconds", new_win)
    await safe_edit_reply_markup(
        callback.message, await generate_flood_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()
