"""Moderation enforcement, tabchi handling, and native purge engine."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import timedelta

from aiogram import Bot, types
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.utils.markdown import hlink

from app.constants import (
    ACTION_DESCRIPTIONS,
    LOCK_ACTIONS,
    MIN_TABCHI_MSG_DELAY,
    NOTIFICATION_COOLDOWN_SECONDS,
    SPAM_PUNISHMENTS,
    TABCHI_PUNISHMENTS,
    WARNING_ACTIONS,
)
from app.db.repositories.groups import (
    add_user_warning,
    get_group_locks,
    get_warning_settings,
    is_group_registered,
    reset_user_warnings,
)
from app.db.repositories.moderation import (
    get_deletion_settings,
    get_spam_settings,
    get_strict_mode_settings,
    get_tabchi_settings,
    increment_spam_violation,
    reset_spam_violations,
)
from app.runtime import runtime
from app.utils.panel_helpers import safe_delete_message, schedule_message_deletion
from app.utils.permissions import get_group_creator_id
from app.utils.time_utils import now_in_tz


async def punish_member(
    bot: Bot, chat_id: int, user_id: int, punishment_str: str, mute_seconds: int | None = None
) -> None:
    """Execute mute, kick, or ban uniformly across spam, flood, strict mode, and warnings."""
    if punishment_str == "بی صدا":
        until = now_in_tz("UTC") + timedelta(seconds=mute_seconds) if mute_seconds else None
        await bot.restrict_chat_member(
            chat_id, user_id, types.ChatPermissions(), until_date=until
        )
    elif punishment_str == "اخراج":
        await bot.ban_chat_member(chat_id, user_id)
        await bot.unban_chat_member(chat_id, user_id)
    elif punishment_str == "مسدود":
        await bot.ban_chat_member(chat_id, user_id)


async def is_user_exempt_from_limit(
    bot: Bot, chat_id: int, user_id: int, settings: dict
) -> bool:
    """Check whether sender is exempt from per-window message limits."""
    target = settings.get("limit_target", 0)
    if target == 0:
        try:
            member = await bot.get_chat_member(chat_id, user_id)
            return member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
        except Exception:
            return False
    if target == 1:
        creator_id = await get_group_creator_id(bot, chat_id)
        return user_id == creator_id
    return False


async def _emit_moderation_notice(
    message: types.Message,
    text: str,
    chat_id: int,
    user_id: int,
    lock_key: str,
    deletion_settings: dict,
    suppress: bool = False,
) -> None:
    """Send moderation notification respecting repeat suppression, cooldown, and auto-delete."""
    if suppress or runtime.is_notified_recently(chat_id, user_id, lock_key):
        return
    sent_msg = await message.answer(text, parse_mode=ParseMode.HTML)
    auto_delete = bool(deletion_settings.get("auto_delete_bot_msgs"))
    delay = int(deletion_settings.get("bot_msgs_delete_delay", 60))
    ttl = delay if auto_delete else NOTIFICATION_COOLDOWN_SECONDS
    runtime.mark_notified(chat_id, user_id, lock_key, sent_msg.message_id, ttl_seconds=ttl)
    if auto_delete:
        asyncio.create_task(
            schedule_message_deletion(sent_msg, delay, chat_id, user_id, lock_key)
        )


async def apply_lock_action(
    bot: Bot, message: types.Message, lock_key: str, lock_name: str
) -> bool:
    """Enforce a lock rule (delete/ban/warn/mute/spam/strict_mode) on non-admin messages."""
    chat_id = message.chat.id
    if not await is_group_registered(chat_id):
        return False

    group_locks = await get_group_locks(chat_id)
    lock_status_index = group_locks.get(lock_key, 0)
    if lock_status_index == 0:
        return False

    # Anonymous channel posts (from_user is None) cannot be muted/warned by user_id, only deleted.
    if message.from_user is None:
        await safe_delete_message(message)
        return True

    user_id = message.from_user.id
    member = await bot.get_chat_member(chat_id, user_id)
    if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
        return False

    action_str = LOCK_ACTIONS[lock_status_index]
    user_mention = hlink(message.from_user.full_name, f"tg://user?id={user_id}")
    deletion_settings = await get_deletion_settings(chat_id)
    spam_settings = await get_spam_settings(chat_id)
    strict_settings = await get_strict_mode_settings(chat_id)

    try:
        _, new_count = await increment_spam_violation(chat_id, user_id, lock_key)

        if spam_settings.get("is_enabled") and new_count >= spam_settings.get("max_violations", 4):
            punishment_idx = spam_settings.get("punishment_action", 0)
            punishment_str = SPAM_PUNISHMENTS[punishment_idx]
            await safe_delete_message(message)
            await punish_member(bot, chat_id, user_id, punishment_str)
            await reset_spam_violations(chat_id, user_id, lock_key)
            spam_text = f"کاربر {user_mention} به دلیل تکرار تخلف ({lock_name})، {punishment_str} شد."
            await _emit_moderation_notice(
                message, spam_text, chat_id, user_id, lock_key, deletion_settings
            )
            return True

        suppress_repeat = bool(
            new_count > 1 and deletion_settings.get("mute_spam_notifications")
        )
        notification_text = (
            f"⫸ کاربر گرامی : {user_mention}\n"
            f"◂ ارسال {lock_name} در گروه ممنوع است و به همین دلیل {ACTION_DESCRIPTIONS.get(action_str, '')} !"
        )

        await safe_delete_message(message)

        if strict_settings.get("is_enabled") and action_str in ("حذف پیام", "اخطار"):
            strict_punishment = SPAM_PUNISHMENTS[strict_settings.get("punishment_action", 0)]
            mute_secs = strict_settings.get("mute_duration_seconds", 3600)
            await punish_member(bot, chat_id, user_id, strict_punishment, mute_seconds=mute_secs)
            strict_text = (
                f"🛡 کاربر {user_mention} در حالت سختگیرانه به دلیل ارسال {lock_name}، "
                f"{strict_punishment} شد."
            )
            if not suppress_repeat:
                sent_msg = await message.answer(strict_text, parse_mode=ParseMode.HTML)
                if strict_settings.get("auto_delete_notification"):
                    delay = int(strict_settings.get("notification_delete_delay", 60))
                    asyncio.create_task(schedule_message_deletion(sent_msg, delay))
            return True

        if action_str == "حذف پیام":
            await _emit_moderation_notice(
                message, notification_text, chat_id, user_id, lock_key, deletion_settings, suppress_repeat
            )
            return True

        if action_str == "مسدود":
            await punish_member(bot, chat_id, user_id, "مسدود")
            await _emit_moderation_notice(
                message, notification_text, chat_id, user_id, lock_key, deletion_settings, suppress_repeat
            )
            return True

        if action_str == "سکوت":
            await punish_member(bot, chat_id, user_id, "بی صدا")
            await _emit_moderation_notice(
                message, notification_text, chat_id, user_id, lock_key, deletion_settings, suppress_repeat
            )
            return True

        if action_str == "اخطار":
            current_warnings = await add_user_warning(chat_id, user_id)
            max_warn, warn_action_idx = await get_warning_settings(chat_id)
            if current_warnings >= max_warn:
                final_action_str = WARNING_ACTIONS[warn_action_idx]
                await punish_member(bot, chat_id, user_id, final_action_str)
                await reset_user_warnings(chat_id, user_id)
                notification_text = (
                    f"کاربر {user_mention} به دلیل رسیدن به {max_warn} اخطار، {final_action_str} شد."
                )
            else:
                notification_text = (
                    f"کاربر {user_mention} [{current_warnings}/{max_warn}] اخطار دریافت کرد و پیامش حذف شد."
                )
            await _emit_moderation_notice(
                message, notification_text, chat_id, user_id, lock_key, deletion_settings, suppress_repeat
            )
            return True

        return False
    except Exception as exc:
        logging.error(
            "Failed to apply lock '%s' for lock_key '%s' in chat %s: %s",
            action_str,
            lock_key,
            chat_id,
            exc,
        )
        return False


async def handle_tabchi_detection(bot: Bot, user: types.User, chat_id: int) -> None:
    """Restrict or ban a detected tabchi account and schedule optional notification deletion."""
    tabchi_settings = await get_tabchi_settings(chat_id)
    punishment_action = tabchi_settings["punishment_action"]
    punishment_text = TABCHI_PUNISHMENTS[punishment_action]
    user_mention = hlink(user.full_name, f"tg://user?id={user.id}")

    try:
        if punishment_action == 0:
            await punish_member(bot, chat_id, user.id, "بی صدا")
        else:
            await punish_member(bot, chat_id, user.id, "مسدود")

        notification_text = f"کاربر {user_mention} به دلیل شناسایی به عنوان تبچی، {punishment_text} شد."
        delay = int(tabchi_settings.get("delete_notification_delay", 60))
        sent_msg = await bot.send_message(chat_id, notification_text, parse_mode=ParseMode.HTML)
        if delay >= MIN_TABCHI_MSG_DELAY:
            asyncio.create_task(schedule_message_deletion(sent_msg, delay))
    except Exception as exc:
        logging.error("Failed to punish tabchi %s in chat %s: %s", user.id, chat_id, exc)


async def purge_messages_natively(bot: Bot, chat_id: int) -> float | None:
    """Delete recent chat history cleanly in <=100-message chunks including message IDs < 100."""
    start_time = time.time()
    try:
        start_msg = await bot.send_message(
            chat_id,
            "◂ ربات درحال پاکسازی تمامی پیام های گروه میباشد لطفا از پیام دادن خودداری کنید زیرا حذف خواهد شد .!",
        )
        cursor_id = start_msg.message_id
        for _ in range(30):
            if cursor_id <= 0:
                break
            end_id = max(0, cursor_id - 100)
            chunk = list(range(cursor_id, end_id, -1))
            if not chunk:
                break
            try:
                await bot.delete_messages(chat_id=chat_id, message_ids=chunk)
                await asyncio.sleep(1.0)
            except TelegramBadRequest:
                await asyncio.sleep(0.5)
            except Exception as exc:
                logging.error("Error deleting message chunk in %s: %s", chat_id, exc)
                await asyncio.sleep(2.0)
            cursor_id = end_id
        return time.time() - start_time
    except Exception as exc:
        logging.error("Failed to purge messages in chat %s: %s", chat_id, exc)
        return None
