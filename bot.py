"""SpectorPoliceBot application entrypoint."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import load_settings
from app.db import close_pool, create_pool, initialize_database
from app.handlers import register_all_routers
from app.services.scheduler_runner import (
    auto_lock_scheduler,
    auto_post_scheduler,
    check_and_close_panels,
    cleanup_scheduler,
    send_trap_message_periodically,
)


def create_dispatcher(settings) -> tuple[Bot, Dispatcher, MemoryStorage]:
    """Build Bot, Dispatcher, and MemoryStorage with registered modular routers."""
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)
    bot = Bot(token=settings.bot_token)
    dp["settings"] = settings
    dp["storage"] = storage
    register_all_routers(dp)
    return bot, dp, storage


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    settings = load_settings()
    await create_pool(settings)
    await initialize_database()

    bot, dp, storage = create_dispatcher(settings)
    bg_tasks = [
        asyncio.create_task(cleanup_scheduler(bot, settings)),
        asyncio.create_task(auto_lock_scheduler(bot, settings)),
        asyncio.create_task(auto_post_scheduler(bot, settings)),
        asyncio.create_task(check_and_close_panels(bot, storage, settings)),
        asyncio.create_task(send_trap_message_periodically(bot, settings)),
    ]

    try:
        me = await bot.get_me()
        print(f"BOT_STARTED: @{me.username} ({me.id})", flush=True)
        await dp.start_polling(bot)
    finally:
        for task in bg_tasks:
            task.cancel()
        await bot.session.close()
        await close_pool()


if __name__ == "__main__":
    print("ربات با موفقیت اجرا شد!")
    asyncio.run(main())
