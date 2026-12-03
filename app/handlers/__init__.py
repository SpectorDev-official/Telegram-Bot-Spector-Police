"""Router registration entrypoint preserving deterministic non-shadowing order."""

from aiogram import Dispatcher

from app.handlers import (
    group_guard,
    group_mode_fsm,
    group_mode_toggles,
    locks,
    member_events,
    panel_nav,
    start,
)


def register_all_routers(dp: Dispatcher) -> None:
    """Attach all feature routers to the Dispatcher in explicit priority order."""
    dp.include_router(start.router)
    dp.include_router(panel_nav.router)
    dp.include_router(locks.router)
    dp.include_router(group_mode_fsm.router)
    dp.include_router(group_mode_toggles.router)
    dp.include_router(member_events.router)
    dp.include_router(group_guard.router)
