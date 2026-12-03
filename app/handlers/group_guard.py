"""Unified non-shadowing group message pipeline, edited message guard, and new-member events."""

from __future__ import annotations

import asyncio
import html
import logging
import random
import re
import time

import emoji
from aiogram import Bot, F, Router, types
from aiogram.enums import ChatMemberStatus, ContentType, ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.markdown import hlink

from app.config import Settings
from app.constants import (
    DUPLICATE_WINDOW_SECONDS,
    ENTITY_LOCK_MAP,
    FLOOD_PUNISHMENTS,
    MEDIA_CONTENT_LOCK_KEYS,
    SWEAR_WORDS,
)
from app.db.repositories.automation import (
    add_verified_user,
    get_auto_lock_settings,
    get_forced_add_settings,
    get_forced_join_settings,
    get_member_verification_settings,
    get_user_add_count,
    get_welcome_settings,
    increment_user_add_count,
    is_new_group_member,
    is_user_verified,
    mark_new_group_member,
)
from app.db.repositories.groups import (
    get_bot_config,
    get_temp_media_settings,
    is_group_registered,
)
from app.db.repositories.moderation import (
    add_global_tabchi,
    get_anti_theft_settings,
    get_deletion_settings,
    get_flood_settings,
    get_limit_settings,
    get_tabchi_settings,
    is_global_tabchi,
)
from app.runtime import runtime
from app.services.lock_engine import (
    apply_lock_action,
    handle_tabchi_detection,
    is_user_exempt_from_limit,
    punish_member,
)
from app.utils.panel_helpers import safe_delete_message, schedule_message_deletion
from app.utils.permissions import get_group_creator_id

router = Router(name="group_guard")

_CONTENT_TYPE_LOCK_MAP = {
    ContentType.VOICE: ("voice", "ویس"),
    ContentType.AUDIO: ("audio", "موزیک"),
    ContentType.VIDEO: ("video", "فیلم"),
    ContentType.VIDEO_NOTE: ("video_note", "فیلم سلفی"),
    ContentType.ANIMATION: ("animation", "گیف"),
    ContentType.PHOTO: ("photo", "عکس"),
    ContentType.DOCUMENT: ("document", "فایل"),
    ContentType.LOCATION: ("location", "موقعیت مکانی"),
    ContentType.CONTACT: ("contact", "مخاطب"),
    ContentType.POLL: ("poll", "نظرسنجی"),
    ContentType.GAME: ("game", "بازی"),
    ContentType.STORY: ("story", "استوری"),
}

_TEMP_MEDIA_CONTENT_MAP = {
    ContentType.PHOTO: "photo",
    ContentType.ANIMATION: "gif",
    ContentType.STICKER: "sticker",
    ContentType.VIDEO: "video",
    ContentType.VOICE: "voice",
    ContentType.AUDIO: "audio",
    ContentType.VIDEO_NOTE: "video_note",
    ContentType.DOCUMENT: "document",
}


@router.edited_message(F.chat.type.in_({"group", "supergroup"}))
async def handle_edits(message: types.Message, bot: Bot) -> None:
    if not await is_group_registered(message.chat.id):
        return
    if message.text or message.caption:
        await apply_lock_action(bot, message, "edit_message", "ویرایش پیام")
    else:
        await apply_lock_action(bot, message, "edit_media", "ویرایش رسانه")


async def _handle_new_members(
    message: types.Message, bot: Bot, settings: Settings
) -> None:
    chat_id = message.chat.id
    if not await is_group_registered(chat_id):
        return

    if message.from_user and not message.from_user.is_bot:
        added_humans = sum(1 for u in message.new_chat_members if not u.is_bot)
        if added_humans > 0:
            await increment_user_add_count(chat_id, message.from_user.id, amount=added_humans)

    deletion_settings = await get_deletion_settings(chat_id)
    if deletion_settings.get("delete_service_msgs"):
        await safe_delete_message(message)

    trap_group_id_str = await get_bot_config("trap_group_id")
    trap_group_id = int(trap_group_id_str) if trap_group_id_str else None
    tabchi_settings = await get_tabchi_settings(chat_id)
    verify_settings = await get_member_verification_settings(chat_id)
    welcome_settings = await get_welcome_settings(chat_id)

    for user in message.new_chat_members:
        if user.is_bot:
            if user.id != bot.id:
                if not await apply_lock_action(bot, message, "bot_join", "ورود ربات"):
                    await apply_lock_action(bot, message, "add_bot", "اضافه کردن ربات")
            continue

        if user.id in settings.sudo_users:
            continue

        await mark_new_group_member(chat_id, user.id)

        if chat_id == trap_group_id:
            try:
                await add_global_tabchi(user.id, f"Joined trap group {trap_group_id}")
                await bot.ban_chat_member(chat_id, user.id)
            except Exception as exc:
                logging.error("Error processing user in trap group: %s", exc)
            continue

        if tabchi_settings["is_enabled"]:
            if await is_global_tabchi(user.id):
                await handle_tabchi_detection(bot, user, chat_id)
                continue
            try:
                user_chat = await bot.get_chat(user.id)
                bio = user_chat.bio or ""
                has_bio_link = bool(re.search(r"https?://\S+|@\w+|#\w+", bio))
                strict_suspicious = tabchi_settings["mode"] == 2 and not user.username
                if has_bio_link or strict_suspicious:
                    reason = "Link/ID in bio" if has_bio_link else "Strict tabchi heuristic (no username)"
                    await add_global_tabchi(user.id, reason)
                    await handle_tabchi_detection(bot, user, chat_id)
                    continue
            except Exception as exc:
                logging.debug("Could not inspect bio for user %s: %s", user.id, exc)

        # Apply member_join / service_msg locks on human join if enabled
        await apply_lock_action(bot, message, "member_join", "ورود عضو")

        # Captcha / verification for new members
        if verify_settings.get("is_enabled") and not await is_user_verified(chat_id, user.id):
            await _send_verification_challenge(bot, chat_id, user, verify_settings)

        # Custom/Default welcome message
        if welcome_settings.get("is_enabled"):
            await _send_welcome_message(message, user, welcome_settings)

    await apply_lock_action(bot, message, "service_msg", "سرویس تلگرام")


async def _send_verification_challenge(
    bot: Bot, chat_id: int, user: types.User, verify_settings: dict
) -> None:
    try:
        member = await bot.get_chat_member(chat_id, user.id)
        if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            return
        await bot.restrict_chat_member(chat_id, user.id, types.ChatPermissions())
    except Exception:
        return

    user_mention = hlink(user.full_name, f"tg://user?id={user.id}")
    delay = int(verify_settings.get("captcha_delete_delay", 120))
    if verify_settings.get("verification_mode", 0) == 0:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="✅ من ربات نیستم", callback_data=f"verify_member:{user.id}")]
            ]
        )
        sent = await bot.send_message(
            chat_id,
            f"🛡 کاربر گرامی {user_mention}، برای فعالیت در گروه روی دکمه زیر بزنید.",
            reply_markup=kb,
            parse_mode=ParseMode.HTML,
        )
    else:
        a, b = random.randint(1, 9), random.randint(1, 9)
        runtime.pending_captchas[(chat_id, user.id)] = str(a + b)
        sent = await bot.send_message(
            chat_id,
            f"🧮 کاربر {user_mention}، لطفاً حاصل عبارت زیر را ارسال کنید تا تایید شوید:\n\n<b>{a} + {b} = ?</b>",
            parse_mode=ParseMode.HTML,
        )
    asyncio.create_task(schedule_message_deletion(sent, delay))


async def _send_welcome_message(
    message: types.Message, user: types.User, welcome_settings: dict
) -> None:
    user_mention = hlink(user.full_name, f"tg://user?id={user.id}")
    group_title = html.escape(message.chat.title or "گروه")
    if welcome_settings.get("message_mode", 0) == 1 and welcome_settings.get("custom_message"):
        text = (
            welcome_settings["custom_message"]
            .replace("{user}", user_mention)
            .replace("{group}", group_title)
        )
    else:
        text = f"🌹 خوش آمدید {user_mention}!\nبه گروه <b>{group_title}</b> خوش آمدید."
    sent = await message.answer(text, parse_mode=ParseMode.HTML)
    if welcome_settings.get("auto_delete"):
        asyncio.create_task(
            schedule_message_deletion(sent, int(welcome_settings.get("delete_delay_seconds", 60)))
        )


async def _check_captcha_answer(message: types.Message, bot: Bot) -> bool:
    key = (message.chat.id, message.from_user.id)
    expected = runtime.pending_captchas.get(key)
    if expected is None:
        return False
    await safe_delete_message(message)
    if message.text and message.text.strip() == expected:
        runtime.pending_captchas.pop(key, None)
        await add_verified_user(message.chat.id, message.from_user.id)
        try:
            await bot.restrict_chat_member(
                message.chat.id,
                message.from_user.id,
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
    return True


async def _check_flood(message: types.Message, bot: Bot) -> bool:
    chat_id, user_id = message.chat.id, message.from_user.id
    flood_settings = await get_flood_settings(chat_id)
    if not flood_settings.get("is_enabled"):
        return False
    member = await bot.get_chat_member(chat_id, user_id)
    if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
        return False

    now_ts = time.time()
    window = flood_settings.get("time_window_seconds", 5)
    max_msgs = flood_settings.get("max_messages", 5)
    bucket = runtime.user_flood_tracker[chat_id][user_id]
    while bucket and now_ts - bucket[0] > window:
        bucket.popleft()
    bucket.append(now_ts)
    if len(bucket) > max_msgs:
        await safe_delete_message(message)
        punish_str = FLOOD_PUNISHMENTS[flood_settings.get("punishment_action", 0)]
        await punish_member(bot, chat_id, user_id, punish_str)
        bucket.clear()
        return True
    return False


async def _check_limit(message: types.Message, bot: Bot) -> bool:
    chat_id, user_id = message.chat.id, message.from_user.id
    limit_settings = await get_limit_settings(chat_id)
    if not limit_settings["is_enabled"]:
        return False
    if await is_user_exempt_from_limit(bot, chat_id, user_id, limit_settings):
        return False

    now_ts = time.time()
    timestamps = runtime.user_message_tracker[chat_id][user_id]
    while timestamps and now_ts - timestamps[0] > limit_settings["timeframe_seconds"]:
        timestamps.popleft()
    if len(timestamps) >= limit_settings["message_limit"]:
        await safe_delete_message(message)
        return True
    timestamps.append(now_ts)
    return False


async def _check_forced_join(message: types.Message, bot: Bot) -> bool:
    chat_id, user_id = message.chat.id, message.from_user.id
    fj = await get_forced_join_settings(chat_id)
    if not fj["is_enabled"] or not fj["target_channel_id"]:
        return False

    member = await bot.get_chat_member(chat_id, user_id)
    is_admin = member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
    target_mode = fj["join_target_mode"]
    should_check = (
        (target_mode == 0 and not is_admin)
        or (target_mode == 1)
        or (target_mode == 2 and is_admin)
    )
    if not should_check:
        return False

    try:
        status = await bot.get_chat_member(chat_id=fj["target_channel_id"], user_id=user_id)
        if status.status not in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED):
            return False
    except Exception:
        pass

    await safe_delete_message(message)
    if runtime.is_notified_recently(chat_id, user_id, "forced_join"):
        return True

    channel_link = fj["target_channel_id"]
    if not channel_link.startswith("https://"):
        channel_link = f"https://t.me/{channel_link.lstrip('@')}"

    if fj["message_mode"] == 1 and fj.get("custom_message"):
        text = fj["custom_message"].replace("{user}", message.from_user.mention_html())
    else:
        text = (
            f"⫸ کاربر گرامی {message.from_user.mention_html()}\n\n"
            "◂ برای پیام دادن دراین گروه باید عضو چنل زیر شوید 👇"
        )

    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="عضویت در کانال", url=channel_link)]]
    )
    sent_msg = await message.answer(text, reply_markup=kb, parse_mode=ParseMode.HTML)
    delay = int(fj["delete_delay_seconds"])
    runtime.mark_notified(chat_id, user_id, "forced_join", sent_msg.message_id, ttl_seconds=delay)
    asyncio.create_task(
        schedule_message_deletion(sent_msg, delay, chat_id, user_id, "forced_join")
    )
    return True


async def _check_forced_add(message: types.Message, bot: Bot) -> bool:
    chat_id, user_id = message.chat.id, message.from_user.id
    fa = await get_forced_add_settings(chat_id)
    if not fa["is_enabled"]:
        return False
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            return False
        # target_users_mode 0 = new members only ("جدید"), 1 = all non-admin members ("همه")
        if fa.get("target_users_mode", 0) == 0 and not await is_new_group_member(chat_id, user_id):
            return False

        required_adds = fa["add_count"]
        user_adds = await get_user_add_count(chat_id, user_id)
        if user_adds >= required_adds:
            return False

        await safe_delete_message(message)
        if runtime.is_notified_recently(chat_id, user_id, "forced_add"):
            return True

        if fa["message_mode"] == 1 and fa.get("custom_message"):
            text = (
                fa["custom_message"]
                .replace("{user}", message.from_user.mention_html())
                .replace("{required}", str(required_adds))
                .replace("{current}", str(user_adds))
            )
        else:
            text = (
                f" کاربر گرامی {message.from_user.mention_html()}،\n\n"
                f"برای فعالیت در گروه باید <b>{required_adds}</b> نفر را اضافه کنید.\n"
                f"شما تاکنون <b>{user_adds}</b> نفر را اضافه کرده‌اید."
            )

        sent_msg = await message.answer(text, parse_mode=ParseMode.HTML)
        delay = int(fa["delete_delay_seconds"])
        runtime.mark_notified(chat_id, user_id, "forced_add", sent_msg.message_id, ttl_seconds=delay)
        asyncio.create_task(
            schedule_message_deletion(sent_msg, delay, chat_id, user_id, "forced_add")
        )
        return True
    except Exception as exc:
        logging.error("Error in Forced Add check for user %s in chat %s: %s", user_id, chat_id, exc)
        return False


async def _check_auto_lock(message: types.Message, bot: Bot) -> bool:
    chat_id, user_id = message.chat.id, message.from_user.id
    lock_settings = await get_auto_lock_settings(chat_id)
    if not lock_settings.get("is_locked"):
        return False
    creator_id = await get_group_creator_id(bot, chat_id)
    if lock_settings.get("absolute_mute"):
        if user_id != creator_id:
            await safe_delete_message(message)
            return True
        return False
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        if member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            await safe_delete_message(message)
            return True
    except Exception:
        await safe_delete_message(message)
        return True
    return False


async def _check_anti_theft(message: types.Message, bot: Bot) -> bool:
    entities = message.entities or message.caption_entities
    if not entities or not message.from_user:
        return False
    chat_id = message.chat.id
    at_settings = await get_anti_theft_settings(chat_id)
    if not at_settings.get("is_enabled"):
        return False
    member = await bot.get_chat_member(chat_id, message.from_user.id)
    if member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
        return False

    body = (message.text if message.entities else message.caption) or ""
    for entity in entities:
        if entity.type in ("url", "text_link"):
            url = entity.url if entity.type == "text_link" else body[entity.offset : entity.offset + entity.length]
            if "t.me/joinchat/" in url or "t.me/+" in url:
                try:
                    await safe_delete_message(message)
                    await bot.ban_chat_member(chat_id, message.from_user.id)
                    if at_settings.get("announce_in_group"):
                        user_mention = hlink(message.from_user.full_name, f"tg://user?id={message.from_user.id}")
                        sent_msg = await message.answer(
                            f"کاربر {user_mention} به دلیل تلاش برای عضو دزدی مسدود و پیام او حذف شد.",
                            parse_mode=ParseMode.HTML,
                        )
                        deletion_settings = await get_deletion_settings(chat_id)
                        if deletion_settings.get("auto_delete_bot_msgs"):
                            asyncio.create_task(
                                schedule_message_deletion(
                                    sent_msg, int(deletion_settings.get("bot_msgs_delete_delay", 60))
                                )
                            )
                    return True
                except Exception as exc:
                    logging.error("Error in anti-theft action: %s", exc)
    return False


async def _check_duplicate_post(message: types.Message, bot: Bot) -> bool:
    signature = (message.text or message.caption or "").strip().lower()
    if not signature:
        return False
    chat_id, user_id = message.chat.id, message.from_user.id
    now_ts = time.time()
    prev = runtime.duplicate_tracker[chat_id].get(user_id)
    runtime.duplicate_tracker[chat_id][user_id] = (signature, now_ts)
    if prev and prev[0] == signature and (now_ts - prev[1]) <= DUPLICATE_WINDOW_SECONDS:
        return await apply_lock_action(bot, message, "duplicate_post", "پست تکراری")
    return False


async def _check_entities_and_content(message: types.Message, bot: Bot) -> None:
    entities = message.entities or message.caption_entities
    if entities:
        handled_locks: set[str] = set()
        for entity in entities:
            if entity.type in ENTITY_LOCK_MAP:
                lock_key, lock_name = ENTITY_LOCK_MAP[entity.type]
                if lock_key not in handled_locks:
                    if await apply_lock_action(bot, message, lock_key, lock_name):
                        return
                    handled_locks.add(lock_key)

    temp_media_settings = await get_temp_media_settings(message.chat.id)
    media_key = _TEMP_MEDIA_CONTENT_MAP.get(message.content_type)
    if message.sticker and not media_key:
        media_key = "sticker"
    if media_key and media_key in temp_media_settings and temp_media_settings[media_key].get("is_enabled"):
        member = await bot.get_chat_member(message.chat.id, message.from_user.id)
        if member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            duration_seconds = int(temp_media_settings[media_key].get("duration_minutes", 1)) * 60
            asyncio.create_task(schedule_message_deletion(message, duration_seconds))
            return

    content_lock = _CONTENT_TYPE_LOCK_MAP.get(message.content_type)
    if content_lock:
        if content_lock[0] in MEDIA_CONTENT_LOCK_KEYS:
            if await apply_lock_action(bot, message, "media", "رسانه"):
                return
        if await apply_lock_action(bot, message, content_lock[0], content_lock[1]):
            return

    if message.sticker:
        if await apply_lock_action(bot, message, "media", "رسانه"):
            return
        if await apply_lock_action(bot, message, "sticker", "استیکر"):
            return
        if message.sticker.is_animated or message.sticker.is_video:
            if await apply_lock_action(bot, message, "animated_sticker", "استیکر متحرک"):
                return

    body_text = message.text or message.caption
    if body_text:
        if message.text and await apply_lock_action(bot, message, "text", "متن"):
            return
        lowered = body_text.lower()
        if any(word in lowered for word in SWEAR_WORDS):
            if await apply_lock_action(bot, message, "swear_words", "فحش"):
                return
        if any(char in emoji.EMOJI_DATA for char in lowered):
            if await apply_lock_action(bot, message, "emoji", "ایموجی"):
                return
        if re.search(r"[a-zA-Z]", lowered):
            if await apply_lock_action(bot, message, "english", "انگلیسی"):
                return
        if re.search(r"[\u0600-\u06FF]", lowered):
            if await apply_lock_action(bot, message, "persian", "فارسی"):
                return


@router.message(F.chat.type.in_({"group", "supergroup"}))
async def handle_group_message(
    message: types.Message, state: FSMContext, bot: Bot, settings: Settings
) -> None:
    """Unified non-shadowing moderation pipeline executed in deterministic priority order."""
    if await state.get_state() is not None:
        return
    chat_id = message.chat.id
    if not await is_group_registered(chat_id):
        return

    # 1. Service messages (join/leave/pin)
    if message.content_type == ContentType.NEW_CHAT_MEMBERS:
        await _handle_new_members(message, bot, settings)
        return
    if message.content_type in (ContentType.LEFT_CHAT_MEMBER, ContentType.PINNED_MESSAGE):
        deletion_settings = await get_deletion_settings(chat_id)
        if deletion_settings.get("delete_service_msgs"):
            await safe_delete_message(message)
            return
        if message.content_type == ContentType.PINNED_MESSAGE:
            if await apply_lock_action(bot, message, "pin", "سنجاق"):
                return
        await apply_lock_action(bot, message, "service_msg", "سرویس تلگرام")
        return

    # Channel posts can arrive with sender_chat and without from_user
    if message.sender_chat and message.sender_chat.type == "channel":
        if await apply_lock_action(bot, message, "channel_post", "پست کانال"):
            return

    if not message.from_user:
        return

    # 2. Numeric captcha reply check
    if await _check_captcha_answer(message, bot):
        return

    # 3. Flood, Limit, Forced Join, Forced Add, Auto Lock, Anti-Theft
    if await _check_flood(message, bot):
        return
    if await _check_limit(message, bot):
        return
    if await _check_forced_join(message, bot):
        return
    if await _check_forced_add(message, bot):
        return
    if await _check_auto_lock(message, bot):
        return
    if await _check_anti_theft(message, bot):
        return

    # 4. Structural locks (forward, reply, comment, inline, duplicate) — continue if not triggered!
    if getattr(message, "forward_date", None) or getattr(message, "forward_origin", None):
        if await apply_lock_action(bot, message, "forward", "فروارد"):
            return
    if message.reply_to_message:
        if message.is_automatic_forward or (
            message.reply_to_message.sender_chat
            and message.reply_to_message.sender_chat.type == "channel"
        ):
            if await apply_lock_action(bot, message, "comment", "کامنت"):
                return
        if await apply_lock_action(bot, message, "reply", "ریپلای"):
            return
    if message.via_bot:
        if await apply_lock_action(bot, message, "inline", "اینلاین"):
            return
    if await _check_duplicate_post(message, bot):
        return

    # 5. Entities, Temporary Media, Content/Media Locks, and Text/Caption Locks
    await _check_entities_and_content(message, bot)
