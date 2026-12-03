"""FSM callbacks and input handlers for auto cleanup, auto lock, auto post, forced join, forced add, welcome, and member captcha."""

from __future__ import annotations

import asyncio

from aiogram import Bot, F, Router, types
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.markdown import hlink

from app.constants import (
    FA_MESSAGE_MODES,
    FA_MODES,
    FJ_MESSAGE_MODES,
    FJ_MODES,
    MIN_FA_ADDS,
    MIN_FA_DELAY,
    MIN_FJ_DELAY,
)
from app.db.repositories.automation import (
    add_verified_user,
    get_auto_cleanup_settings,
    get_auto_lock_settings,
    get_auto_post_settings,
    get_forced_add_settings,
    get_forced_join_settings,
    set_auto_cleanup_setting,
    set_auto_lock_setting,
    set_auto_post_setting,
    set_forced_add_setting,
    set_forced_join_setting,
    set_welcome_setting,
)
from app.keyboards.group_mode import (
    generate_auto_cleanup_keyboard,
    generate_auto_lock_keyboard,
    generate_auto_post_keyboard,
    generate_forced_add_keyboard,
    generate_forced_join_keyboard,
    generate_welcome_keyboard,
)
from app.runtime import runtime
from app.states import (
    AutoCleanupForm,
    AutoLockForm,
    AutoPostForm,
    ForcedAddForm,
    ForcedJoinForm,
    WelcomeForm,
)
from app.utils.panel_helpers import (
    reset_panel_timer,
    safe_delete_message,
    safe_edit_by_id,
    safe_edit_reply_markup,
    safe_edit_text,
    schedule_message_deletion,
)
from app.utils.permissions import verify_panel_callback
from app.utils.time_utils import parse_and_normalize_hhmm

router = Router(name="group_mode_fsm")


async def _refresh_timer(chat_id: int, message_id: int, owner_id: int) -> None:
    await reset_panel_timer(chat_id, message_id, owner_id=owner_id)


def _cancel_kb(prefix: str, owner_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="• بازگشت •", callback_data=f"{prefix}:{owner_id}")]]
    )


# --- Member Captcha Verification Callback ---
@router.callback_query(F.data.startswith("verify_member:"))
async def handle_verify_member_button(callback: types.CallbackQuery, bot: Bot) -> None:
    if not callback.message:
        return
    try:
        _, target_user_str = callback.data.split(":", 1)
        target_user_id = int(target_user_str)
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return

    if callback.from_user.id != target_user_id:
        await callback.answer("این دکمه فقط برای کاربر جدید است.", show_alert=True)
        return

    chat_id = callback.message.chat.id
    await add_verified_user(chat_id, target_user_id)
    runtime.pending_captchas.pop((chat_id, target_user_id), None)
    try:
        await bot.restrict_chat_member(
            chat_id,
            target_user_id,
            types.ChatPermissions(
                can_send_messages=True,
                can_send_audios=True,
                can_send_documents=True,
                can_send_photos=True,
                can_send_videos=True,
                can_send_video_notes=True,
                can_send_voice_notes=True,
                can_send_polls=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True,
                can_invite_users=True,
            ),
        )
    except Exception:
        pass
    await safe_delete_message(callback.message)
    await callback.answer("هویت شما تایید شد! اکنون می‌توانید پیام بفرستید.", show_alert=True)


# --- Auto Cleanup ---
@router.callback_query(F.data.startswith("toggle_ac_status:"))
async def toggle_auto_cleanup_status(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_auto_cleanup_settings(chat_id)
    new_status = not cur["is_enabled"]
    await set_auto_cleanup_setting(chat_id, "is_enabled", new_status)
    await safe_edit_reply_markup(
        callback.message, await generate_auto_cleanup_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"پاکسازی خودکار {'فعال' if new_status else 'غیرفعال'} شد.")


@router.callback_query(F.data.startswith("set_ac_schedule:"))
async def set_auto_cleanup_schedule(
    callback: types.CallbackQuery, state: FSMContext
) -> None:
    parts = await verify_panel_callback(callback, 4, -1, _refresh_timer)
    if not parts:
        return
    schedule_num, action, owner_id = int(parts[1]), parts[2], int(parts[3])
    chat_id = callback.message.chat.id
    if action == "clear":
        await set_auto_cleanup_setting(chat_id, f"schedule_{schedule_num}", None)
        await safe_edit_reply_markup(
            callback.message,
            await generate_auto_cleanup_keyboard(chat_id, owner_id),
            callback=callback,
        )
        await callback.answer(f"زمان نوبت {schedule_num} حذف شد.")
        return

    if action == "set":
        await state.set_state(AutoCleanupForm.waiting_for_time)
        await state.update_data(
            schedule_num=schedule_num, owner_id=owner_id, panel_message_id=callback.message.message_id
        )
        await safe_edit_text(
            callback.message,
            "لطفا ساعت مورد نظر خود را برای پاکسازی ارسال کنید.\n\nبه طور مثال: `11:30` یا `08:00`",
            reply_markup=_cancel_kb("ac_cancel", owner_id),
            parse_mode="Markdown",
            callback=callback,
        )
        await callback.answer()


@router.callback_query(F.data.startswith("ac_cancel:"))
async def cancel_time_setting(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.clear()
    await safe_edit_text(
        callback.message,
        "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ پاکسازی خودکار ━┅─",
        reply_markup=await generate_auto_cleanup_keyboard(callback.message.chat.id, owner_id),
        callback=callback,
    )
    await callback.answer("عملیات لغو شد.")


@router.message(AutoCleanupForm.waiting_for_time)
async def process_cleanup_time(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    schedule_num = data.get("schedule_num")
    if not message.from_user or message.from_user.id != owner_id:
        return

    await safe_delete_message(message)
    normalized = parse_and_normalize_hhmm(message.text)
    if not normalized:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ فرمت ساعت نامعتبر است.\nلطفا دوباره با فرمت `HH:MM` ارسال کنید. مثال: `11:30`",
            reply_markup=_cancel_kb("ac_cancel", owner_id),
            parse_mode="Markdown",
        )
        return

    await set_auto_cleanup_setting(message.chat.id, f"schedule_{schedule_num}", normalized)
    await state.clear()
    await safe_edit_by_id(
        bot,
        message.chat.id,
        panel_message_id,
        "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ پاکسازی خودکار ━┅─",
        reply_markup=await generate_auto_cleanup_keyboard(message.chat.id, owner_id),
        parse_mode=ParseMode.HTML,
    )


# --- Auto Lock ---
@router.callback_query(F.data.startswith("toggle_al_setting:"))
async def handle_toggle_auto_lock_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_auto_lock_settings(chat_id)
    new_status = not cur.get(key)
    await set_auto_lock_setting(chat_id, key, new_status)
    await safe_edit_reply_markup(
        callback.message, await generate_auto_lock_keyboard(chat_id, owner_id), callback=callback
    )
    status_fa = "فعال" if new_status else "غیرفعال"
    label = "قفل خودکار" if key == "is_enabled" else "خاموشی مطلق"
    await callback.answer(f"{label} {status_fa} شد.")


@router.callback_query(F.data.startswith("set_al_time:"))
async def set_auto_lock_time(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    time_type, owner_id = parts[1], int(parts[2])
    await state.set_state(AutoLockForm.waiting_for_time)
    await state.update_data(
        time_type=time_type, owner_id=owner_id, panel_message_id=callback.message.message_id
    )
    time_fa = "قفل" if time_type == "lock_time" else "باز شدن"
    await safe_edit_text(
        callback.message,
        f"لطفا ساعت مورد نظر خود را برای {time_fa} گروه ارسال کنید.\n\nبه طور مثال: `23:30` یا `08:00`",
        reply_markup=_cancel_kb("al_cancel", owner_id),
        parse_mode="Markdown",
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("al_cancel:"))
async def cancel_lock_time_setting(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.clear()
    await safe_edit_text(
        callback.message,
        f"تنظیمات قفل خودکار را وارد کنید:\n─┅━ {hlink('قفل خودکار', f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=await generate_auto_lock_keyboard(callback.message.chat.id, owner_id),
        callback=callback,
    )
    await callback.answer("عملیات لغو شد.")


@router.message(AutoLockForm.waiting_for_time)
async def process_lock_time(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    time_type = data.get("time_type")
    if not message.from_user or message.from_user.id != owner_id:
        return

    await safe_delete_message(message)
    normalized = parse_and_normalize_hhmm(message.text)
    if not normalized:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ فرمت ساعت نامعتبر است.\nلطفا دوباره با فرمت `HH:MM` ارسال کنید. مثال: `23:00`",
            reply_markup=_cancel_kb("al_cancel", owner_id),
            parse_mode="Markdown",
        )
        return

    await set_auto_lock_setting(message.chat.id, time_type, normalized)
    await state.clear()
    await safe_edit_by_id(
        bot,
        message.chat.id,
        panel_message_id,
        f"تنظیمات قفل خودکار را وارد کنید:\n─┅━ {hlink('قفل خودکار', f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=await generate_auto_lock_keyboard(message.chat.id, owner_id),
        parse_mode=ParseMode.HTML,
    )


@router.callback_query(F.data.startswith("manual_unlock:"))
async def manual_unlock_group(callback: types.CallbackQuery, bot: Bot) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    chat_id = callback.message.chat.id
    cur = await get_auto_lock_settings(chat_id)
    if not cur["is_locked"]:
        await callback.answer("گروه در حال حاضر قفل نیست.", show_alert=True)
        return
    await set_auto_lock_setting(chat_id, "is_locked", False)
    await bot.send_message(chat_id, "⫸ کاربران گرامی \n\n◂  گروه توسط مدیر باز شد .")
    await callback.answer("گروه با موفقیت باز شد.", show_alert=True)


# --- Auto Post ---
@router.callback_query(F.data.startswith("toggle_ap_status:"))
async def toggle_auto_post_status(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_auto_post_settings(chat_id)
    new_status = not cur["is_enabled"]
    await set_auto_post_setting(chat_id, "is_enabled", new_status)
    await safe_edit_reply_markup(
        callback.message, await generate_auto_post_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"پست خودکار {'فعال' if new_status else 'غیرفعال'} شد.")


@router.callback_query(F.data.startswith("set_ap_schedule:"))
async def set_auto_post_schedule(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 4, -1, _refresh_timer)
    if not parts:
        return
    schedule_num, action, owner_id = int(parts[1]), parts[2], int(parts[3])
    chat_id = callback.message.chat.id
    if action == "clear":
        await set_auto_post_setting(chat_id, f"schedule_{schedule_num}", None)
        await safe_edit_reply_markup(
            callback.message, await generate_auto_post_keyboard(chat_id, owner_id), callback=callback
        )
        await callback.answer(f"پست زمانبندی شده نوبت {schedule_num} حذف شد.")
        return

    if action == "set":
        await state.set_state(AutoPostForm.waiting_for_time)
        await state.update_data(
            schedule_num=schedule_num, owner_id=owner_id, panel_message_id=callback.message.message_id
        )
        await safe_edit_text(
            callback.message,
            "لطفا ساعت ارسال پست را وارد کنید.\n\nمثال: `14:30`",
            reply_markup=_cancel_kb("ap_cancel", owner_id),
            parse_mode="Markdown",
            callback=callback,
        )
        await callback.answer()


@router.callback_query(F.data.startswith("ap_cancel:"))
async def cancel_post_setting(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.clear()
    await safe_edit_text(
        callback.message,
        "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ پست خودکار ━┅─",
        reply_markup=await generate_auto_post_keyboard(callback.message.chat.id, owner_id),
        callback=callback,
    )
    await callback.answer("عملیات لغو شد.")


@router.message(AutoPostForm.waiting_for_time)
async def process_post_time(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    if not message.from_user or message.from_user.id != owner_id:
        return

    await safe_delete_message(message)
    normalized = parse_and_normalize_hhmm(message.text)
    if not normalized:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ فرمت ساعت نامعتبر است.\nلطفا دوباره با فرمت `HH:MM` ارسال کنید.",
            reply_markup=_cancel_kb("ap_cancel", owner_id),
            parse_mode="Markdown",
        )
        return

    await state.update_data(time=normalized)
    await state.set_state(AutoPostForm.waiting_for_message)
    await safe_edit_by_id(
        bot,
        message.chat.id,
        panel_message_id,
        "✅ زمان تنظیم شد.\n\nحالا پستی که میخواهید ارسال شود را به **همینجا** ارسال یا فوروارد کنید.",
        reply_markup=_cancel_kb("ap_cancel", owner_id),
        parse_mode="Markdown",
    )


@router.message(AutoPostForm.waiting_for_message)
async def process_post_message(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    schedule_num = data.get("schedule_num")
    scheduled_time = data.get("time")
    if not message.from_user or message.from_user.id != owner_id:
        return

    try:
        post_ref = f"{message.chat.id}:{message.message_id}"
        await set_auto_post_setting(message.chat.id, f"schedule_{schedule_num}", scheduled_time)
        await set_auto_post_setting(message.chat.id, f"post_ref_{schedule_num}", post_ref)
        temp_msg = await message.reply("✅ پیام شما در نوبت ارسال قرار گرفت.")
        asyncio.create_task(schedule_message_deletion(temp_msg, 4))
    finally:
        await state.clear()

    await safe_edit_by_id(
        bot,
        message.chat.id,
        panel_message_id,
        "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ پست خودکار ━┅─",
        reply_markup=await generate_auto_post_keyboard(message.chat.id, owner_id),
        parse_mode=ParseMode.HTML,
    )


# --- Forced Join ---
@router.callback_query(F.data.startswith("toggle_fj_setting:"))
async def toggle_forced_join_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_forced_join_settings(chat_id)
    new_val = (cur["message_mode"] + 1) % len(FJ_MESSAGE_MODES) if key == "message_mode" else not cur.get(key)
    await set_forced_join_setting(chat_id, key, new_val)
    await safe_edit_reply_markup(
        callback.message, await generate_forced_join_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_fj_mode:"))
async def change_forced_join_mode(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_forced_join_settings(chat_id)
    new_mode = (cur["join_target_mode"] + 1) % len(FJ_MODES)
    await set_forced_join_setting(chat_id, "join_target_mode", new_mode)
    await safe_edit_reply_markup(
        callback.message, await generate_forced_join_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"حالت به '{FJ_MODES[new_mode]}' تغییر کرد.")


@router.callback_query(F.data.startswith("change_fj_delay:"))
async def change_forced_join_delay(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_forced_join_settings(chat_id)
    new_delay = cur["delete_delay_seconds"] + amount
    if new_delay < MIN_FJ_DELAY:
        await callback.answer(f"حداقل زمان حذف باید {MIN_FJ_DELAY} ثانیه باشد.", show_alert=True)
        return
    await set_forced_join_setting(chat_id, "delete_delay_seconds", new_delay)
    await safe_edit_reply_markup(
        callback.message, await generate_forced_join_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("set_fj_"))
async def set_forced_join_options(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    action_type, owner_id = parts[0].split("_")[2], int(parts[1])
    await state.update_data(owner_id=owner_id, panel_message_id=callback.message.message_id)
    cancel_kb = _cancel_kb("fj_cancel", owner_id)
    if action_type == "channel":
        await state.set_state(ForcedJoinForm.waiting_for_channel)
        await safe_edit_text(
            callback.message,
            "لطفا یوزرنیم کانال (مثلا @channel) یا لینک خصوصی آن را ارسال کنید.",
            reply_markup=cancel_kb,
            parse_mode=None,
            callback=callback,
        )
    elif action_type == "text":
        await state.set_state(ForcedJoinForm.waiting_for_text)
        await safe_edit_text(
            callback.message,
            "لطفا متن دلخواه خود را ارسال کنید.\nمیتوانید از متغیر {user} برای منشن کردن کاربر استفاده کنید.",
            reply_markup=cancel_kb,
            parse_mode=None,
            callback=callback,
        )
    await callback.answer()


@router.callback_query(F.data.startswith("fj_cancel:"))
async def cancel_fj_input(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.clear()
    await safe_edit_text(
        callback.message,
        f"تنظیمات اجبار حضور را وارد کنید:\n─┅━ {hlink('اجبار حضور', f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=await generate_forced_join_keyboard(callback.message.chat.id, owner_id),
        callback=callback,
    )
    await callback.answer("عملیات لغو شد.")


@router.message(ForcedJoinForm.waiting_for_channel)
async def process_fj_channel(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    if not message.from_user or message.from_user.id != owner_id:
        return

    await safe_delete_message(message)
    if not message.text:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ لطفاً فقط یوزرنیم متنی کانال (مثل `@channel`) ارسال کنید.",
            reply_markup=_cancel_kb("fj_cancel", owner_id),
            parse_mode="Markdown",
        )
        return

    channel_id = message.text.strip()
    try:
        await bot.get_chat(channel_id)
        await set_forced_join_setting(message.chat.id, "target_channel_id", channel_id)
        await state.clear()
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            f"تنظیمات اجبار حضور را وارد کنید:\n─┅━ {hlink('اجبار حضور', f'tg://user?id={owner_id}')} ━┅─",
            reply_markup=await generate_forced_join_keyboard(message.chat.id, owner_id),
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ کانال یافت نشد یا ربات در آن ادمین نیست. لطفا دوباره تلاش کنید.",
            reply_markup=_cancel_kb("fj_cancel", owner_id),
            parse_mode=None,
        )


@router.message(ForcedJoinForm.waiting_for_text)
async def process_fj_text(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    if not message.from_user or message.from_user.id != owner_id:
        return

    await safe_delete_message(message)
    if not message.text:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ لطفاً یک پیام متنی ارسال کنید.",
            reply_markup=_cancel_kb("fj_cancel", owner_id),
            parse_mode=None,
        )
        return

    await set_forced_join_setting(message.chat.id, "custom_message", message.text)
    await state.clear()
    await safe_edit_by_id(
        bot,
        message.chat.id,
        panel_message_id,
        f"تنظیمات اجبار حضور را وارد کنید:\n─┅━ {hlink('اجبار حضور', f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=await generate_forced_join_keyboard(message.chat.id, owner_id),
        parse_mode=ParseMode.HTML,
    )


# --- Forced Add ---
@router.callback_query(F.data.startswith("toggle_fa_setting:"))
async def toggle_forced_add_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_forced_add_settings(chat_id)
    new_val = (cur["message_mode"] + 1) % len(FA_MESSAGE_MODES) if key == "message_mode" else not cur.get(key)
    await set_forced_add_setting(chat_id, key, new_val)
    await safe_edit_reply_markup(
        callback.message, await generate_forced_add_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_fa_mode:"))
async def change_forced_add_mode(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    chat_id = callback.message.chat.id
    cur = await get_forced_add_settings(chat_id)
    new_mode = (cur["target_users_mode"] + 1) % len(FA_MODES)
    await set_forced_add_setting(chat_id, "target_users_mode", new_mode)
    await safe_edit_reply_markup(
        callback.message, await generate_forced_add_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer(f"وضعیت به '{FA_MODES[new_mode]}' تغییر کرد.")


@router.callback_query(F.data.startswith("change_fa_count:"))
async def change_forced_add_count(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_forced_add_settings(chat_id)
    new_count = cur["add_count"] + amount
    if new_count < MIN_FA_ADDS:
        await callback.answer(f"حداقل تعداد اد باید {MIN_FA_ADDS} باشد.", show_alert=True)
        return
    await set_forced_add_setting(chat_id, "add_count", new_count)
    await safe_edit_reply_markup(
        callback.message, await generate_forced_add_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("change_fa_delay:"))
async def change_forced_add_delay(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    amount, owner_id = int(parts[1]), int(parts[2])
    chat_id = callback.message.chat.id
    cur = await get_forced_add_settings(chat_id)
    new_delay = cur["delete_delay_seconds"] + amount
    if new_delay < MIN_FA_DELAY:
        await callback.answer(f"حداقل زمان حذف باید {MIN_FA_DELAY} ثانیه باشد.", show_alert=True)
        return
    await set_forced_add_setting(chat_id, "delete_delay_seconds", new_delay)
    await safe_edit_reply_markup(
        callback.message, await generate_forced_add_keyboard(chat_id, owner_id), callback=callback
    )
    await callback.answer()


@router.callback_query(F.data.startswith("set_fa_text:"))
async def set_forced_add_text(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.set_state(ForcedAddForm.waiting_for_text)
    await state.update_data(owner_id=owner_id, panel_message_id=callback.message.message_id)
    text = (
        "لطفا متن دلخواه خود را ارسال کنید.\n"
        "میتوانید از متغیر های زیر استفاده کنید:\n"
        "`{user}` - منشن کاربر\n"
        "`{required}` - تعداد اد مورد نیاز\n"
        "`{current}` - تعداد اد فعلی کاربر"
    )
    await safe_edit_text(
        callback.message,
        text,
        reply_markup=_cancel_kb("fa_cancel", owner_id),
        parse_mode="Markdown",
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("fa_cancel:"))
async def cancel_fa_input(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.clear()
    await safe_edit_text(
        callback.message,
        "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ اجبار عضویت ━┅─",
        reply_markup=await generate_forced_add_keyboard(callback.message.chat.id, owner_id),
        callback=callback,
    )
    await callback.answer("عملیات لغو شد.")


@router.message(ForcedAddForm.waiting_for_text)
async def process_fa_text(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    if not message.from_user or message.from_user.id != owner_id:
        return

    await safe_delete_message(message)
    if not message.text:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ لطفاً فقط متن معتبر ارسال کنید.",
            reply_markup=_cancel_kb("fa_cancel", owner_id),
            parse_mode=None,
        )
        return

    await set_forced_add_setting(message.chat.id, "custom_message", message.text)
    await state.clear()
    await safe_edit_by_id(
        bot,
        message.chat.id,
        panel_message_id,
        "• تنظیمات مورد نظر خود را اعمال کنید :\n─┅━ اجبار عضویت ━┅─",
        reply_markup=await generate_forced_add_keyboard(message.chat.id, owner_id),
        parse_mode=ParseMode.HTML,
    )


# --- Custom Welcome Text FSM ---
@router.callback_query(F.data.startswith("set_welcome_text:"))
async def set_welcome_text(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.set_state(WelcomeForm.waiting_for_text)
    await state.update_data(owner_id=owner_id, panel_message_id=callback.message.message_id)
    await safe_edit_text(
        callback.message,
        "لطفا متن خوش آمدگویی دلخواه خود را ارسال کنید.\nمتغیرها: `{user}` (منشن کاربر)، `{group}` (نام گروه)",
        reply_markup=_cancel_kb("welcome_cancel", owner_id),
        parse_mode="Markdown",
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("welcome_cancel:"))
async def cancel_welcome_text(callback: types.CallbackQuery, state: FSMContext) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    await state.clear()
    await safe_edit_text(
        callback.message,
        "• تنظیمات پیام خوش آمدگویی را اعمال کنید :\n─┅━ خوش آمدگویی ━┅─",
        reply_markup=await generate_welcome_keyboard(callback.message.chat.id, owner_id),
        callback=callback,
    )
    await callback.answer("عملیات لغو شد.")


@router.message(WelcomeForm.waiting_for_text)
async def process_welcome_text(message: types.Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    owner_id = data.get("owner_id")
    panel_message_id = data.get("panel_message_id")
    if not message.from_user or message.from_user.id != owner_id:
        return

    await safe_delete_message(message)
    if not message.text:
        await safe_edit_by_id(
            bot,
            message.chat.id,
            panel_message_id,
            "❌ لطفاً فقط متن معتبر برای خوش آمدگویی ارسال کنید.",
            reply_markup=_cancel_kb("welcome_cancel", owner_id),
            parse_mode=None,
        )
        return

    await set_welcome_setting(message.chat.id, "custom_message", message.text)
    await state.clear()
    await safe_edit_by_id(
        bot,
        message.chat.id,
        panel_message_id,
        "• تنظیمات پیام خوش آمدگویی را اعمال کنید :\n─┅━ خوش آمدگویی ━┅─",
        reply_markup=await generate_welcome_keyboard(message.chat.id, owner_id),
        parse_mode=ParseMode.HTML,
    )
