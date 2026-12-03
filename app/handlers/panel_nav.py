"""Panel open/close, navigation, noop buttons, admin permissions, deletion & spam handlers."""

from __future__ import annotations

from aiogram import Bot, F, Router, types
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.fsm.storage.base import BaseStorage
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.markdown import hlink

from app.config import Settings
from app.constants import MIN_BOT_MSG_DELAY, MIN_SPAM_VIOLATIONS, SPAM_PUNISHMENTS
from app.db.repositories.groups import (
    get_admin_permissions,
    get_group_stats,
    is_group_registered,
    revoke_all_admin_permissions,
    set_admin_permission,
)
from app.db.repositories.moderation import (
    get_deletion_settings,
    get_spam_settings,
    set_deletion_setting,
    set_spam_setting,
)
from app.keyboards.group_mode import generate_group_mode_keyboard
from app.keyboards.locks import generate_locks_keyboard, generate_media_locks_keyboard
from app.keyboards.panel import (
    generate_admin_perms_keyboard,
    generate_back_to_main_keyboard,
    generate_deletion_panel_keyboard,
    generate_main_panel_keyboard,
    generate_management_mode_keyboard,
    generate_management_overview_keyboard,
    generate_settings_keyboard,
)
from app.texts import PANEL_HELP_TEXT, PANEL_SUPPORT_TEXT
from app.utils.panel_helpers import (
    cancel_panel_timer,
    reset_panel_timer,
    safe_edit_reply_markup,
    safe_edit_text,
)
from app.utils.permissions import check_admin_permission, verify_panel_callback

router = Router(name="panel_nav")


async def _refresh_timer(chat_id: int, message_id: int, owner_id: int) -> None:
    await reset_panel_timer(chat_id, message_id, owner_id=owner_id)


@router.callback_query(F.data == "noop")
async def handle_noop(callback: types.CallbackQuery) -> None:
    """Acknowledge informational/display-only inline buttons cleanly without client spinner hangs."""
    await callback.answer()


@router.message(F.text.in_({"پنل", "فهرست"}), F.chat.type.in_({"group", "supergroup"}))
async def show_admin_panel(
    message: types.Message, bot: Bot, settings: Settings
) -> None:
    if not message.from_user or not await is_group_registered(message.chat.id):
        return
    if not await check_admin_permission(
        bot, message.chat.id, message.from_user.id, "can_access_panel", settings.sudo_users
    ):
        return

    user_id = message.from_user.id
    panel_message = await message.reply(
        f"⑆ بخش مورد نظر را انتخاب کنید :\n─┅━ {hlink('صفحه اصلی', f'tg://user?id={user_id}')} ━┅─",
        reply_markup=generate_main_panel_keyboard(user_id),
        parse_mode=ParseMode.HTML,
    )
    await reset_panel_timer(
        panel_message.chat.id,
        panel_message.message_id,
        owner_id=user_id,
        seconds=settings.panel_inactivity_seconds,
    )


@router.callback_query(F.data.startswith("panel_"))
async def handle_admin_panel_callback(
    callback: types.CallbackQuery, bot: Bot, storage: BaseStorage, settings: Settings
) -> None:
    if not callback.message or not await is_group_registered(callback.message.chat.id):
        await callback.answer()
        return

    try:
        action, owner_id_str = callback.data.split(":", 1)
        owner_id = int(owner_id_str)
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return

    if callback.from_user.id != owner_id:
        clicker = await bot.get_chat_member(callback.message.chat.id, callback.from_user.id)
        deny_msg = (
            "شما به پنل دسترسی ندارید"
            if clicker.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
            else "این پنل برای شما باز نشده است !"
        )
        await callback.answer(deny_msg, show_alert=True)
        return

    action_name = action.split("_", 1)[1]
    chat_id = callback.message.chat.id
    msg_id = callback.message.message_id

    if action_name == "close":
        await cancel_panel_timer(chat_id, msg_id, bot_id=bot.id, storage=storage)
        await safe_edit_text(
            callback.message,
            "• فهرست با موفقیت بسته شد !",
            reply_markup=None,
            parse_mode=None,
            callback=callback,
        )
        await callback.answer()
        return

    await reset_panel_timer(chat_id, msg_id, owner_id=owner_id, seconds=settings.panel_inactivity_seconds)

    if not await check_admin_permission(
        bot, chat_id, callback.from_user.id, "can_access_panel", settings.sudo_users
    ):
        await callback.answer("شما دسترسی به این بخش را ندارید.", show_alert=True)
        return

    if action_name == "settings":
        await safe_edit_text(
            callback.message,
            f"⑆ بخش مورد نظر را انتخاب کنید :\n─┅━ {hlink('صفحه تنظیمات', f'tg://user?id={owner_id}')} ━┅─",
            reply_markup=generate_settings_keyboard(owner_id),
            callback=callback,
        )
    elif action_name == "main_locks":
        if not await check_admin_permission(
            bot, chat_id, callback.from_user.id, "can_manage_locks", settings.sudo_users
        ):
            await callback.answer("شما دسترسی به مدیریت قفل ها را ندارید.", show_alert=True)
            return
        keyboard = await generate_locks_keyboard(chat_id, owner_id, 0)
        await safe_edit_text(
            callback.message,
            f"• وضعیت قفل های اصلی :\n─┅━ {hlink('صفحه اول', f'tg://user?id={owner_id}')} ━┅─",
            reply_markup=keyboard,
            callback=callback,
        )
    elif action_name == "media_locks":
        if not await check_admin_permission(
            bot, chat_id, callback.from_user.id, "can_manage_locks", settings.sudo_users
        ):
            await callback.answer("شما دسترسی به مدیریت قفل ها را ندارید.", show_alert=True)
            return
        keyboard = await generate_media_locks_keyboard(chat_id, owner_id, 0)
        await safe_edit_text(
            callback.message,
            f"• وضعیت قفل های رسانه :\n─┅━ {hlink('صفحه اول', f'tg://user?id={owner_id}')} ━┅─",
            reply_markup=keyboard,
            callback=callback,
        )
    elif action_name == "back_to_main":
        await safe_edit_text(
            callback.message,
            f"⑆ بخش مورد نظر را انتخاب کنید :\n─┅━ {hlink('صفحه اصلی', f'tg://user?id={owner_id}')} ━┅─",
            reply_markup=generate_main_panel_keyboard(owner_id),
            callback=callback,
        )
    elif action_name == "group_mode":
        if not await check_admin_permission(
            bot, chat_id, callback.from_user.id, "can_manage_group_mode", settings.sudo_users
        ):
            await callback.answer("شما دسترسی به مدیریت حالت گروه را ندارید.", show_alert=True)
            return
        await safe_edit_text(
            callback.message,
            f"⑆ بخش مورد نظر را در حالت گروه انتخاب کنید:\n─┅━ {hlink('حالت گروه', f'tg://user?id={owner_id}')} ━┅─",
            reply_markup=generate_group_mode_keyboard(owner_id),
            callback=callback,
        )
    elif action_name == "management":
        stats = await get_group_stats(chat_id)
        summary = (
            f"📊 <b>وضعیت مدیریتی گروه</b>\n\n"
            f"• قفل‌های فعال: <b>{stats['active_locks']}</b>\n"
            f"• کاربران دارای اخطار فعال: <b>{stats['warned_users']}</b>\n"
            f"• سقف اخطار: <b>{stats['max_warnings']}</b>"
        )
        await safe_edit_text(
            callback.message,
            summary,
            reply_markup=generate_management_overview_keyboard(owner_id),
            callback=callback,
        )
    elif action_name == "support":
        await safe_edit_text(
            callback.message,
            PANEL_SUPPORT_TEXT,
            reply_markup=generate_back_to_main_keyboard(owner_id),
            callback=callback,
        )
    elif action_name == "help":
        await safe_edit_text(
            callback.message,
            PANEL_HELP_TEXT,
            reply_markup=generate_back_to_main_keyboard(owner_id),
            callback=callback,
        )

    await callback.answer()


@router.callback_query(F.data.startswith("management_mode_panel:"))
async def handle_management_mode_panel(callback: types.CallbackQuery, bot: Bot) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    member = await bot.get_chat_member(callback.message.chat.id, callback.from_user.id)
    if member.status != ChatMemberStatus.CREATOR:
        await callback.answer("این بخش فقط برای مالک گروه در دسترس است!", show_alert=True)
        return
    await safe_edit_text(
        callback.message,
        f"⑆ بخش مورد نظر را انتخاب کنید :\n─┅━ {hlink('صفحه مدیریت', f'tg://user?id={owner_id}')} ━┅─",
        reply_markup=generate_management_mode_keyboard(owner_id),
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("manage_access_list:"))
async def handle_manage_access_list(callback: types.CallbackQuery, bot: Bot) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    member = await bot.get_chat_member(callback.message.chat.id, callback.from_user.id)
    if member.status != ChatMemberStatus.CREATOR:
        await callback.answer("این بخش فقط برای مالک گروه در دسترس است!", show_alert=True)
        return
    admins = await bot.get_chat_administrators(callback.message.chat.id)
    rows = [
        [
            InlineKeyboardButton(
                text=admin.user.full_name,
                callback_data=f"admin_perms:{admin.user.id}:{owner_id}",
            )
        ]
        for admin in admins
        if not admin.user.is_bot and admin.status != ChatMemberStatus.CREATOR
    ]
    rows.append([InlineKeyboardButton(text="• بازگشت", callback_data=f"management_mode_panel:{owner_id}")])
    await safe_edit_text(
        callback.message,
        "ادمینی را برای مدیریت دسترسی انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode=None,
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_perms:"))
async def handle_admin_perms_panel(callback: types.CallbackQuery, bot: Bot) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    try:
        admin_id, owner_id = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return
    admin_user = await bot.get_chat(admin_id)
    keyboard = await generate_admin_perms_keyboard(callback.message.chat.id, admin_id, owner_id)
    await safe_edit_text(
        callback.message,
        f"درحال مدیریت دسترسی برای: {admin_user.full_name}",
        reply_markup=keyboard,
        parse_mode=None,
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("toggle_perm:"))
async def handle_toggle_admin_perm(callback: types.CallbackQuery, bot: Bot) -> None:
    parts = await verify_panel_callback(callback, 4, -1, _refresh_timer)
    if not parts:
        return
    try:
        admin_id, perm_key, owner_id = int(parts[1]), parts[2], int(parts[3])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return
    caller = await bot.get_chat_member(callback.message.chat.id, callback.from_user.id)
    if caller.status != ChatMemberStatus.CREATOR:
        await callback.answer("فقط مالک گروه میتواند دسترسی ها را تغییر دهد!", show_alert=True)
        return
    current = await get_admin_permissions(callback.message.chat.id, admin_id)
    await set_admin_permission(callback.message.chat.id, admin_id, perm_key, not current.get(perm_key, True))
    keyboard = await generate_admin_perms_keyboard(callback.message.chat.id, admin_id, owner_id)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()


@router.callback_query(F.data.startswith("revoke_perms:"))
async def handle_revoke_admin_perms(callback: types.CallbackQuery, bot: Bot) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    try:
        admin_id, owner_id = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return
    caller = await bot.get_chat_member(callback.message.chat.id, callback.from_user.id)
    if caller.status != ChatMemberStatus.CREATOR:
        await callback.answer("فقط مالک گروه میتواند دسترسی ها را تغییر دهد!", show_alert=True)
        return
    await revoke_all_admin_permissions(callback.message.chat.id, admin_id)
    keyboard = await generate_admin_perms_keyboard(callback.message.chat.id, admin_id, owner_id)
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer("تمام دسترسی های پنل برای این ادمین گرفته شد.")


def _extract_back_cb(message: types.Message | None) -> str | None:
    if not message or not message.reply_markup:
        return None
    for row in reversed(message.reply_markup.inline_keyboard):
        for btn in row:
            if btn.callback_data and (
                btn.callback_data.startswith("panel_group_mode:")
                or btn.callback_data.startswith("management_mode_panel:")
            ):
                return btn.callback_data
    return None


@router.callback_query(F.data.startswith("manage_deletion_panel:"))
async def handle_deletion_panel(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    keyboard = await generate_deletion_panel_keyboard(callback.message.chat.id, owner_id)
    await safe_edit_text(
        callback.message,
        "بخش مدیریت حذف و تکرار را تنظیم کنید:",
        reply_markup=keyboard,
        parse_mode=None,
        callback=callback,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("toggle_del_setting:"))
async def handle_toggle_deletion_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    current = await get_deletion_settings(callback.message.chat.id)
    await set_deletion_setting(callback.message.chat.id, key, not current.get(key, False))
    keyboard = await generate_deletion_panel_keyboard(
        callback.message.chat.id, owner_id, back_cb=_extract_back_cb(callback.message)
    )
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()


@router.callback_query(F.data.startswith("change_del_delay:"))
async def handle_change_bot_msg_delay(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    try:
        amount, owner_id = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return
    settings = await get_deletion_settings(callback.message.chat.id)
    new_delay = settings.get("bot_msgs_delete_delay", 60) + amount
    if new_delay < MIN_BOT_MSG_DELAY:
        await callback.answer(f"حداقل زمان باید {MIN_BOT_MSG_DELAY} ثانیه باشد.", show_alert=True)
        return
    await set_deletion_setting(callback.message.chat.id, "bot_msgs_delete_delay", new_delay)
    keyboard = await generate_deletion_panel_keyboard(
        callback.message.chat.id, owner_id, back_cb=_extract_back_cb(callback.message)
    )
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()


@router.callback_query(F.data.startswith("toggle_spam_setting:"))
async def handle_toggle_spam_setting(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    key, owner_id = parts[1], int(parts[2])
    current = await get_spam_settings(callback.message.chat.id)
    await set_spam_setting(callback.message.chat.id, key, not current.get(key, False))
    keyboard = await generate_deletion_panel_keyboard(
        callback.message.chat.id, owner_id, back_cb=_extract_back_cb(callback.message)
    )
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()


@router.callback_query(F.data.startswith("change_spam_count:"))
async def handle_change_spam_count(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 3, -1, _refresh_timer)
    if not parts:
        return
    try:
        amount, owner_id = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return
    settings = await get_spam_settings(callback.message.chat.id)
    new_max = settings.get("max_violations", 4) + amount
    if new_max < MIN_SPAM_VIOLATIONS:
        await callback.answer(f"حداقل تعداد تکرار باید {MIN_SPAM_VIOLATIONS} باشد.", show_alert=True)
        return
    await set_spam_setting(callback.message.chat.id, "max_violations", new_max)
    keyboard = await generate_deletion_panel_keyboard(
        callback.message.chat.id, owner_id, back_cb=_extract_back_cb(callback.message)
    )
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer()


@router.callback_query(F.data.startswith("change_spam_punishment:"))
async def handle_change_spam_punishment(callback: types.CallbackQuery) -> None:
    parts = await verify_panel_callback(callback, 2, -1, _refresh_timer)
    if not parts:
        return
    owner_id = int(parts[1])
    settings = await get_spam_settings(callback.message.chat.id)
    new_idx = (settings.get("punishment_action", 0) + 1) % len(SPAM_PUNISHMENTS)
    await set_spam_setting(callback.message.chat.id, "punishment_action", new_idx)
    keyboard = await generate_deletion_panel_keyboard(
        callback.message.chat.id, owner_id, back_cb=_extract_back_cb(callback.message)
    )
    await safe_edit_reply_markup(callback.message, keyboard, callback=callback)
    await callback.answer(f"مجازات تکرار به {SPAM_PUNISHMENTS[new_idx]} تغییر کرد")
