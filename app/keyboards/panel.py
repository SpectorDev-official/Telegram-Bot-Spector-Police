"""Main panel, settings, management overview, support, help, access, and deletion/spam keyboards."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.constants import SPAM_PUNISHMENTS
from app.db.repositories.groups import get_admin_permissions
from app.db.repositories.moderation import get_deletion_settings, get_spam_settings


def generate_main_panel_keyboard(owner_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="• تنظیمات", callback_data=f"panel_settings:{owner_id}"),
                InlineKeyboardButton(text="• مدیریت", callback_data=f"panel_management:{owner_id}"),
            ],
            [
                InlineKeyboardButton(text="• پشتیبانی", callback_data=f"panel_support:{owner_id}"),
                InlineKeyboardButton(text="• راهنما", callback_data=f"panel_help:{owner_id}"),
            ],
            [InlineKeyboardButton(text="• بستن •", callback_data=f"panel_close:{owner_id}")],
        ]
    )


def generate_settings_keyboard(owner_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="• قفل های اصلی", callback_data=f"panel_main_locks:{owner_id}")],
            [InlineKeyboardButton(text="• قفل های رسانه", callback_data=f"panel_media_locks:{owner_id}")],
            [InlineKeyboardButton(text="• حالت مدیریت", callback_data=f"management_mode_panel:{owner_id}")],
            [InlineKeyboardButton(text="• حالت گروه", callback_data=f"panel_group_mode:{owner_id}")],
            [InlineKeyboardButton(text="• بازگشت •", callback_data=f"panel_back_to_main:{owner_id}")],
        ]
    )


def generate_back_to_main_keyboard(owner_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="• بازگشت •", callback_data=f"panel_back_to_main:{owner_id}")]
        ]
    )


def generate_management_overview_keyboard(owner_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="مدیریت دسترسی", callback_data=f"manage_access_list:{owner_id}")],
            [InlineKeyboardButton(text="مدیریت حذف و تکرار", callback_data=f"manage_deletion_panel:{owner_id}")],
            [InlineKeyboardButton(text="• بازگشت •", callback_data=f"panel_back_to_main:{owner_id}")],
        ]
    )


def generate_management_mode_keyboard(owner_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="مدیریت دسترسی", callback_data=f"manage_access_list:{owner_id}")],
            [InlineKeyboardButton(text="مدیریت حذف", callback_data=f"manage_deletion_panel:{owner_id}")],
            [InlineKeyboardButton(text="• بازگشت", callback_data=f"panel_settings:{owner_id}")],
        ]
    )


async def generate_admin_perms_keyboard(
    chat_id: int, admin_id: int, owner_id: int
) -> InlineKeyboardMarkup:
    perms = await get_admin_permissions(chat_id, admin_id)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"دسترسی به دستور دادن: {'✓' if perms['can_use_commands'] else '✘'}",
                    callback_data=f"toggle_perm:{admin_id}:can_use_commands:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"دسترسی به پنل: {'✓' if perms['can_access_panel'] else '✘'}",
                    callback_data=f"toggle_perm:{admin_id}:can_access_panel:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"دسترسی به قفل ها: {'✓' if perms['can_manage_locks'] else '✘'}",
                    callback_data=f"toggle_perm:{admin_id}:can_manage_locks:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"دسترسی به حالت گروه: {'✓' if perms['can_manage_group_mode'] else '✘'}",
                    callback_data=f"toggle_perm:{admin_id}:can_manage_group_mode:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="عزل تمامی دسترسی ادمین به پنل",
                    callback_data=f"revoke_perms:{admin_id}:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text="• بازگشت", callback_data=f"manage_access_list:{owner_id}")],
        ]
    )


async def generate_deletion_panel_keyboard(
    chat_id: int, owner_id: int, back_cb: str | None = None
) -> InlineKeyboardMarkup:
    del_settings = await get_deletion_settings(chat_id)
    spam_settings = await get_spam_settings(chat_id)

    auto_delete_status = "✓" if del_settings.get("auto_delete_bot_msgs") else "✘"
    delay = del_settings.get("bot_msgs_delete_delay", 60)
    service_msg_status = "✓" if del_settings.get("delete_service_msgs") else "✘"
    spam_status = "✓" if spam_settings.get("is_enabled") else "✘"
    max_violations = spam_settings.get("max_violations", 4)
    punishment_idx = spam_settings.get("punishment_action", 0)
    punishment_text = SPAM_PUNISHMENTS[punishment_idx]
    mute_notifications_status = "✓" if del_settings.get("mute_spam_notifications") else "✘"
    back_callback = back_cb or f"management_mode_panel:{owner_id}"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"حذف خودکار پیام ربات: {auto_delete_status}",
                    callback_data=f"toggle_del_setting:auto_delete_bot_msgs:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text=f"زمان حذف خودکار: {delay} ثانیه", callback_data="noop")],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_del_delay:-10:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_del_delay:-5:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_del_delay:5:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_del_delay:10:{owner_id}"),
            ],
            [
                InlineKeyboardButton(
                    text=f"حذف اعلانات تلگرام: {service_msg_status}",
                    callback_data=f"toggle_del_setting:delete_service_msgs:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text="-" * 30, callback_data="noop")],
            [
                InlineKeyboardButton(
                    text=f"قفل تکرار: {spam_status}",
                    callback_data=f"toggle_spam_setting:is_enabled:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text=f"حداکثر تکرار: {max_violations}", callback_data="noop")],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_spam_count:-2:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_spam_count:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_spam_count:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_spam_count:2:{owner_id}"),
            ],
            [
                InlineKeyboardButton(
                    text=f"مجازات: {punishment_text}",
                    callback_data=f"change_spam_punishment:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"عدم اخطار در تکرار تخلف: {mute_notifications_status}",
                    callback_data=f"toggle_del_setting:mute_spam_notifications:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text="• بازگشت", callback_data=back_callback)],
        ]
    )
