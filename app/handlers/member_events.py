"""Chat member update events (anti-betrayal protection)."""

from __future__ import annotations

import logging
import time

from aiogram import Bot, Router
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import ChatMemberUpdated
from aiogram.utils.markdown import hlink

from app.config import Settings
from app.db.repositories.groups import is_group_registered
from app.db.repositories.moderation import get_anti_betrayal_settings
from app.runtime import runtime

router = Router(name="member_events")


@router.chat_member()
async def on_chat_member_update(
    event: ChatMemberUpdated, bot: Bot, settings: Settings
) -> None:
    if event.new_chat_member.user.id == bot.id:
        return
    if not await is_group_registered(event.chat.id):
        return
    if (
        event.new_chat_member.status != ChatMemberStatus.KICKED
        or event.old_chat_member.status == ChatMemberStatus.KICKED
    ):
        return

    chat_id = event.chat.id
    admin_id = event.from_user.id
    if admin_id == bot.id or admin_id in settings.sudo_users:
        return

    try:
        admin_member = await bot.get_chat_member(chat_id, admin_id)
        if admin_member.status == ChatMemberStatus.CREATOR:
            return
    except TelegramBadRequest:
        return

    ab_settings = await get_anti_betrayal_settings(chat_id)
    if not ab_settings.get("is_enabled"):
        return

    current_time = time.time()
    timeframe_seconds = ab_settings.get("timeframe_minutes", 2) * 60
    # Mode 1 ("مطلق") demotes immediately on the first unauthorized kick; mode 0 ("هوشمند") uses sensitivity.
    effective_sensitivity = 1 if ab_settings.get("mode", 0) == 1 else ab_settings.get("sensitivity", 8)

    ban_times = runtime.admin_ban_tracker[chat_id][admin_id]
    while ban_times and current_time - ban_times[0] > timeframe_seconds:
        ban_times.popleft()
    ban_times.append(current_time)

    if len(ban_times) >= effective_sensitivity:
        admin_mention = hlink(event.from_user.full_name, f"tg://user?id={admin_id}")
        try:
            await bot.promote_chat_member(
                chat_id=chat_id,
                user_id=admin_id,
                is_anonymous=False,
                can_manage_chat=False,
                can_delete_messages=False,
                can_manage_video_chats=False,
                can_restrict_members=False,
                can_promote_members=False,
                can_change_info=False,
                can_invite_users=False,
                can_pin_messages=False,
            )
            await bot.send_message(
                chat_id,
                f"🚨 <b>اخطار ضد خیانت</b> 🚨\n\n"
                f"ادمین {admin_mention} به دلیل اخراج بیش از حد کاربران ({len(ban_times)} کاربر در "
                f"{ab_settings['timeframe_minutes']} دقیقه)، از تمام دسترسی‌های ادمینی عزل شد.",
                parse_mode=ParseMode.HTML,
            )
            ban_times.clear()
        except TelegramBadRequest:
            await bot.send_message(
                chat_id,
                f"🚨 <b>اخطار ضد خیانت</b> 🚨\n\n"
                f"ادمین {admin_mention} در حال اخراج بیش از حد کاربران است!\n"
                f"ربات قادر به عزل ایشان نیست. لطفاً بررسی کنید.",
                parse_mode=ParseMode.HTML,
            )
        except Exception as exc:
            logging.error("Error in anti-betrayal action for chat %s: %s", chat_id, exc)
