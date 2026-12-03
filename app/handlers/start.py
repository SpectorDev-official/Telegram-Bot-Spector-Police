"""PV /start, info menus, group install/reinstall, and SUDO trap setup handlers."""

from __future__ import annotations

import logging

from aiogram import Bot, F, Router, types
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.filters import CommandStart
from aiogram.types import ChatMemberUpdated

from app.config import Settings
from app.db.repositories.groups import add_group, is_group_registered, set_bot_config, set_group_lock
from app.keyboards.start import back_to_start_keyboard, install_keyboard, main_keyboard
from app.texts import (
    DIFF_TEXT,
    FEATURES_TEXT,
    HISTORY_TEXT,
    INSTALL_SUCCESS_TEXT,
    REINSTALL_SUCCESS_TEXT,
    START_TEXT,
    WHY_US_TEXT,
)

router = Router(name="start")


@router.message(CommandStart(), F.chat.type == "private")
async def send_welcome(message: types.Message) -> None:
    user_mention = message.from_user.mention_html()
    await message.answer(
        START_TEXT.format(user_mention=user_mention),
        reply_markup=main_keyboard,
        parse_mode=ParseMode.HTML,
    )


@router.callback_query(F.data.in_(["why_us", "history", "features", "diff", "back_to_start"]))
async def start_menu_callbacks(callback: types.CallbackQuery) -> None:
    query_data = callback.data
    try:
        if query_data == "back_to_start":
            user_mention = callback.from_user.mention_html()
            await callback.message.edit_text(
                START_TEXT.format(user_mention=user_mention),
                reply_markup=main_keyboard,
                parse_mode=ParseMode.HTML,
            )
        else:
            text_map = {
                "why_us": WHY_US_TEXT,
                "history": HISTORY_TEXT,
                "features": FEATURES_TEXT,
                "diff": DIFF_TEXT,
            }
            await callback.message.edit_text(
                text=text_map[query_data],
                reply_markup=back_to_start_keyboard,
                parse_mode=ParseMode.HTML,
            )
    except TelegramRetryAfter as exc:
        await callback.answer(f"لطفاً {exc.retry_after} ثانیه صبر کنید.", show_alert=True)
    except TelegramBadRequest:
        pass
    await callback.answer()


@router.my_chat_member()
async def on_my_chat_member(event: ChatMemberUpdated, bot: Bot) -> None:
    if event.new_chat_member.user.id != bot.id:
        return
    if event.new_chat_member.status not in (
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
    ) or event.old_chat_member.status not in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED):
        return

    chat_id = event.chat.id
    if not await is_group_registered(chat_id):
        await add_group(chat_id)
        await set_group_lock(chat_id, "link", 1)
        await set_group_lock(chat_id, "forward", 1)
        await set_group_lock(chat_id, "bot_join", 2)
        text = INSTALL_SUCCESS_TEXT
    else:
        text = REINSTALL_SUCCESS_TEXT

    try:
        await bot.send_message(chat_id, text, reply_markup=install_keyboard)
    except Exception as exc:
        logging.error("Could not send install message to %s: %s", chat_id, exc)


@router.message(F.text == "تنظیم تبچی", F.chat.type.in_({"group", "supergroup"}))
async def set_trap_group(message: types.Message, settings: Settings) -> None:
    if not message.from_user or message.from_user.id not in settings.sudo_users:
        return
    await set_bot_config("trap_group_id", message.chat.id)
    await message.reply(
        f"✅ گروه با شناسه `{message.chat.id}` با موفقیت به عنوان گروه تله تبچی تنظیم شد.",
        parse_mode="Markdown",
    )
