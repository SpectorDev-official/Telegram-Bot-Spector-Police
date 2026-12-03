"""Permission checks and shared callback owner guards."""

from __future__ import annotations

from aiogram import Bot, types
from aiogram.enums import ChatMemberStatus

from app.db.repositories.groups import get_admin_permissions, is_group_registered
from app.runtime import runtime


async def check_admin_permission(
    bot: Bot, chat_id: int, admin_id: int, permission_key: str, sudo_users: tuple[int, ...]
) -> bool:
    """Return whether user is SUDO, creator, or has the requested panel permission."""
    if admin_id in sudo_users:
        return True
    member = await bot.get_chat_member(chat_id, admin_id)
    if member.status == ChatMemberStatus.CREATOR:
        return True
    if member.status != ChatMemberStatus.ADMINISTRATOR:
        return False
    permissions = await get_admin_permissions(chat_id, admin_id)
    return bool(permissions.get(permission_key, True))


async def get_group_creator_id(bot: Bot, chat_id: int) -> int | None:
    """Resolve and cache the group's Telegram creator user ID."""
    if chat_id in runtime.group_creators:
        return runtime.group_creators[chat_id]
    try:
        admins = await bot.get_chat_administrators(chat_id)
        for admin in admins:
            if admin.status == ChatMemberStatus.CREATOR:
                runtime.group_creators[chat_id] = admin.user.id
                return admin.user.id
    except Exception:
        return None
    return None


async def verify_panel_callback(
    callback: types.CallbackQuery,
    parts_count: int = 2,
    owner_index: int = -1,
    reset_timer_fn=None,
) -> list[str] | None:
    """Validate group registration, callback token format, owner match, and timer refresh."""
    if not callback.message or not await is_group_registered(callback.message.chat.id):
        await callback.answer()
        return None

    parts = callback.data.split(":")
    if len(parts) != parts_count:
        await callback.answer("خطا!", show_alert=True)
        return None
    try:
        owner_id = int(parts[owner_index])
    except ValueError:
        await callback.answer("خطا!", show_alert=True)
        return None

    if callback.from_user.id != owner_id:
        await callback.answer("این پنل برای شما باز نشده است!", show_alert=True)
        return None

    if reset_timer_fn is not None:
        await reset_timer_fn(callback.message.chat.id, callback.message.message_id, owner_id)
    return parts
