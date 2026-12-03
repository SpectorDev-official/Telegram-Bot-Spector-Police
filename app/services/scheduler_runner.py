"""Background schedulers for auto-cleanup, auto-lock, auto-post, panel expiry, and tabchi traps."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.storage.base import BaseStorage

from app.config import Settings
from app.db.repositories.automation import (
    get_all_active_lock_schedules,
    get_all_active_post_schedules,
    get_all_active_schedules_with_last_run,
    set_auto_lock_setting,
    update_cleanup_last_run,
    update_post_last_run,
)
from app.db.repositories.groups import get_bot_config, get_expired_panels
from app.db.repositories.moderation import get_all_active_tabchi_groups
from app.services.lock_engine import purge_messages_natively
from app.utils.panel_helpers import cancel_panel_timer
from app.utils.time_utils import now_in_tz

_running_cleanups: set[tuple[int, int]] = set()
_last_auto_lock_tick: dict[int, str] = {}
_last_auto_unlock_tick: dict[int, str] = {}


async def _run_cleanup_job(
    bot: Bot, group_id: int, schedule_num: int, settings: Settings
) -> None:
    job_key = (group_id, schedule_num)
    if job_key in _running_cleanups:
        return
    _running_cleanups.add(job_key)
    try:
        run_date = now_in_tz(settings.timezone_name).date()
        duration = await purge_messages_natively(bot, group_id)
        if duration is not None:
            await update_cleanup_last_run(group_id, schedule_num, run_date)
            text = (
                "• همه پیام های گروه پاکسازی شدند !\n"
                "⋆ حالت : خودکار نوبتی\n"
                f"◂ زمان سپری شده : {duration:.3f} ثانیه."
            )
            await bot.send_message(group_id, text)
        else:
            await bot.send_message(group_id, "خطایی در هنگام پاکسازی رخ داد.")
    except Exception as exc:
        logging.error("Cleanup job failed (%s, slot %s): %s", group_id, schedule_num, exc)
    finally:
        _running_cleanups.discard(job_key)


async def cleanup_scheduler(bot: Bot, settings: Settings) -> None:
    while True:
        try:
            now_dt = now_in_tz(settings.timezone_name)
            now_hm = now_dt.strftime("%H:%M")
            now_date = now_dt.date()
            schedules = await get_all_active_schedules_with_last_run()
            for schedule in schedules:
                if schedule["time"] == now_hm:
                    last_run = schedule["last_run"]
                    if last_run is None or last_run < now_date:
                        asyncio.create_task(
                            _run_cleanup_job(
                                bot, schedule["group_id"], schedule["schedule_num"], settings
                            )
                        )
        except Exception as exc:
            logging.error("Error in cleanup scheduler: %s", exc)
        await asyncio.sleep(settings.scheduler_poll_seconds)


async def auto_lock_scheduler(bot: Bot, settings: Settings) -> None:
    while True:
        try:
            now_hm = now_in_tz(settings.timezone_name).strftime("%H:%M")
            schedules = await get_all_active_lock_schedules()
            for schedule in schedules:
                group_id = schedule["group_id"]
                is_locked = schedule["is_locked"]
                lock_time = schedule["lock_time"]
                unlock_time = schedule["unlock_time"]

                if lock_time == now_hm and not is_locked and _last_auto_lock_tick.get(group_id) != now_hm:
                    _last_auto_lock_tick[group_id] = now_hm
                    await set_auto_lock_setting(group_id, "is_locked", True)
                    unlock_display = unlock_time or "نامشخص"
                    lock_text = (
                        "⫸ کاربران گرامی \n\n"
                        "◂ حالت قفل خودکار گروه فعال شده است لطفا از ارسال پیام جداََ خودداری فرمایید باتشکر .\n\n"
                        f"ساعت غیرفعال شدن قفل خودکار : {unlock_display}"
                    )
                    try:
                        await bot.send_message(group_id, lock_text)
                    except Exception as exc:
                        logging.error("Could not send auto-lock message to %s: %s", group_id, exc)

                if unlock_time == now_hm and is_locked and _last_auto_unlock_tick.get(group_id) != now_hm:
                    _last_auto_unlock_tick[group_id] = now_hm
                    await set_auto_lock_setting(group_id, "is_locked", False)
                    unlock_text = "⫸ کاربران گرامی \n\n◂ حالت قفل خودکار گروه غیرفعال شد ."
                    try:
                        await bot.send_message(group_id, unlock_text)
                    except Exception as exc:
                        logging.error("Could not send auto-unlock message to %s: %s", group_id, exc)
        except Exception as exc:
            logging.error("Error in auto lock scheduler: %s", exc)
        await asyncio.sleep(settings.scheduler_poll_seconds)


async def auto_post_scheduler(bot: Bot, settings: Settings) -> None:
    while True:
        try:
            now_dt = now_in_tz(settings.timezone_name)
            now_hm = now_dt.strftime("%H:%M")
            now_date = now_dt.date()
            schedules = await get_all_active_post_schedules()
            for schedule in schedules:
                if schedule["time"] != now_hm:
                    continue
                last_run = schedule["last_run"]
                if last_run is not None and last_run >= now_date:
                    continue

                group_id = schedule["group_id"]
                schedule_num = schedule["schedule_num"]
                try:
                    from_chat_id, message_id = map(int, schedule["post_ref"].split(":"))
                    await bot.copy_message(
                        chat_id=group_id, from_chat_id=from_chat_id, message_id=message_id
                    )
                except Exception as exc:
                    logging.error("Failed to auto-post to %s: %s", group_id, exc)
                    try:
                        await bot.send_message(
                            group_id,
                            f"⚠️ خطایی در ارسال پست خودکار نوبت {schedule_num} رخ داد. ممکن است پست اصلی حذف شده باشد.",
                        )
                    except Exception:
                        pass
                    continue

                try:
                    await update_post_last_run(group_id, schedule_num, now_date)
                except Exception as exc:
                    logging.error(
                        "Auto-post sent to %s (slot %s), but DB last_run update failed: %s",
                        group_id,
                        schedule_num,
                        exc,
                    )
        except Exception as exc:
            logging.error("Error in auto post scheduler: %s", exc)
        await asyncio.sleep(settings.scheduler_poll_seconds)


async def check_and_close_panels(
    bot: Bot, storage: BaseStorage, settings: Settings
) -> None:
    while True:
        try:
            expired_panels = await get_expired_panels()
            for chat_id, message_id in expired_panels:
                try:
                    await bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=message_id,
                        text="• فهرست به دلیل عدم فعالیت بسته شد !",
                        reply_markup=None,
                    )
                except (TelegramBadRequest, TelegramForbiddenError):
                    pass
                except Exception as exc:
                    logging.error("Error closing panel (%s, %s): %s", chat_id, message_id, exc)
                finally:
                    await cancel_panel_timer(chat_id, message_id, bot_id=bot.id, storage=storage)
        except Exception as exc:
            logging.error("Error in panel checker loop: %s", exc)
        await asyncio.sleep(settings.panel_check_seconds)


async def send_trap_message_periodically(bot: Bot, settings: Settings) -> None:
    while True:
        await asyncio.sleep(settings.trap_interval_seconds)
        try:
            trap_group_id_str = await get_bot_config("trap_group_id")
            if not trap_group_id_str:
                continue
            trap_group_id = int(trap_group_id_str)
            try:
                invite_link = await bot.create_chat_invite_link(
                    chat_id=trap_group_id, expire_date=datetime.now() + timedelta(minutes=35)
                )
            except Exception as exc:
                logging.error(
                    "Could not create invite link for trap group %s: %s", trap_group_id, exc
                )
                continue

            for group_id in await get_all_active_tabchi_groups():
                if group_id == trap_group_id:
                    continue
                try:
                    sent_msg = await bot.send_message(
                        group_id,
                        f"⛔️ این یک لینک تله برای ربات‌های تبلیغاتی است، عضو نشوید!\n{invite_link.invite_link}",
                    )
                    await asyncio.sleep(3)
                    await sent_msg.delete()
                except Exception as exc:
                    logging.error("Could not send/delete trap message in %s: %s", group_id, exc)
        except Exception as exc:
            logging.error("Error in trap message loop: %s", exc)
