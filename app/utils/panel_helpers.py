"""Panel lifecycle helpers, safe edits, and scheduled message deletion."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot, types
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.fsm.storage.base import BaseStorage, StorageKey

from app.db.repositories.groups import add_or_update_panel_timer, remove_panel_timer
from app.runtime import runtime


async def reset_panel_timer(
    chat_id: int, message_id: int, owner_id: int | None = None, seconds: int = 60
) -> None:
    """Refresh panel inactivity expiry and track owner for FSM cleanup."""
    if owner_id is not None:
        runtime.panel_owners[(chat_id, message_id)] = owner_id
    close_time = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=seconds)
    await add_or_update_panel_timer(chat_id, message_id, close_time)


async def cancel_panel_timer(
    chat_id: int, message_id: int, bot_id: int | None = None, storage: BaseStorage | None = None
) -> None:
    """Cancel panel timer and clear any orphaned FSM state bound to that panel."""
    owner_id = runtime.panel_owners.pop((chat_id, message_id), None)
    await remove_panel_timer(chat_id, message_id)
    if owner_id is not None and bot_id is not None and storage is not None:
        key = StorageKey(bot_id=bot_id, chat_id=chat_id, user_id=owner_id)
        try:
            data = await storage.get_data(key)
            if not data or data.get("panel_message_id") == message_id:
                await storage.set_state(key, None)
                await storage.set_data(key, {})
        except Exception as exc:
            logging.debug("Could not clear FSM state for (%s, %s): %s", chat_id, owner_id, exc)


async def schedule_message_deletion(
    message: types.Message,
    delay_seconds: int,
    chat_id: int | None = None,
    user_id: int | None = None,
    lock_key: str | None = None,
) -> None:
    """Delete a message after a delay and clear its notification tracking key."""
    await asyncio.sleep(delay_seconds)
    try:
        await message.delete()
    except Exception:
        pass
    finally:
        if chat_id and user_id and lock_key:
            runtime.clear_notified(chat_id, user_id, lock_key, expected_msg_id=message.message_id)


async def safe_delete_message(message: types.Message) -> None:
    """Delete a Telegram message ignoring expected missing/permission errors."""
    try:
        await message.delete()
    except Exception:
        pass


async def safe_edit_text(
    message: types.Message,
    text: str,
    reply_markup: types.InlineKeyboardMarkup | None = None,
    parse_mode: str | None = ParseMode.HTML,
    callback: types.CallbackQuery | None = None,
) -> None:
    """Edit message text handling unmodified-message and flood-control errors cleanly."""
    try:
        await message.edit_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
    except TelegramRetryAfter as exc:
        if callback is not None:
            await callback.answer(
                f"لطفاً {exc.retry_after} ثانیه صبر کنید (محدودیت تلگرام).",
                show_alert=True,
            )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            logging.warning("safe_edit_text failed in %s: %s", message.chat.id, exc)


async def safe_edit_reply_markup(
    message: types.Message,
    reply_markup: types.InlineKeyboardMarkup | None,
    callback: types.CallbackQuery | None = None,
) -> None:
    """Edit inline keyboard handling unmodified-markup and flood-control errors cleanly."""
    try:
        await message.edit_reply_markup(reply_markup=reply_markup)
    except TelegramRetryAfter as exc:
        if callback is not None:
            await callback.answer(
                f"لطفاً {exc.retry_after} ثانیه صبر کنید (محدودیت تلگرام).",
                show_alert=True,
            )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            logging.warning("safe_edit_reply_markup failed in %s: %s", message.chat.id, exc)


async def safe_edit_by_id(
    bot: Bot,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: types.InlineKeyboardMarkup | None = None,
    parse_mode: str | None = ParseMode.HTML,
) -> None:
    """Edit message by chat_id/message_id safely from FSM handlers."""
    try:
        await bot.edit_message_text(
            text=text,
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            logging.warning("safe_edit_by_id failed (%s, %s): %s", chat_id, message_id, exc)
    except Exception as exc:
        logging.warning("safe_edit_by_id error (%s, %s): %s", chat_id, message_id, exc)
