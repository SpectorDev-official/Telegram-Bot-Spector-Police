"""Group Mode inline keyboards (anti-theft, betrayal, tabchi, schedules, forced join/add, limit, welcome, verification, strict mode, flood)."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.constants import (
    AB_MODES,
    FA_MESSAGE_MODES,
    FA_MODES,
    FJ_MESSAGE_MODES,
    FJ_MODES,
    FLOOD_PUNISHMENTS,
    LIMIT_TARGETS,
    SLOT_NUM_FA,
    STRICT_PUNISHMENTS,
    TABCHI_MODES,
    TABCHI_PUNISHMENTS,
    VERIFICATION_MODES,
    WELCOME_MESSAGE_MODES,
)
from app.db.repositories.automation import (
    get_auto_cleanup_settings,
    get_auto_lock_settings,
    get_auto_post_settings,
    get_forced_add_settings,
    get_forced_join_settings,
    get_member_verification_settings,
    get_welcome_settings,
)
from app.db.repositories.moderation import (
    get_anti_betrayal_settings,
    get_anti_theft_settings,
    get_flood_settings,
    get_limit_settings,
    get_strict_mode_settings,
    get_tabchi_settings,
)
from app.utils.time_utils import format_time_limit, now_in_tz


def generate_group_mode_keyboard(owner_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="• ضد ممبر دزد", callback_data=f"gm:member_theft:{owner_id}"),
                InlineKeyboardButton(text="• ضد خیانت", callback_data=f"gm:betrayal:{owner_id}"),
            ],
            [InlineKeyboardButton(text="• ضد تبچی", callback_data=f"gm:tabchi:{owner_id}")],
            [
                InlineKeyboardButton(text="• پاکسازی خودکار", callback_data=f"gm:auto_clean:{owner_id}"),
                InlineKeyboardButton(text="• قفل خودکار", callback_data=f"gm:auto_lock:{owner_id}"),
            ],
            [InlineKeyboardButton(text="• پست خودکار", callback_data=f"gm:auto_post:{owner_id}")],
            [
                InlineKeyboardButton(text="• اجبار حضور", callback_data=f"gm:force_presence:{owner_id}"),
                InlineKeyboardButton(text="• اجبار عضویت", callback_data=f"gm:force_join:{owner_id}"),
            ],
            [InlineKeyboardButton(text="• لیمیت", callback_data=f"gm:limit:{owner_id}")],
            [
                InlineKeyboardButton(text="• سختگیرانه", callback_data=f"gm:strict_mode:{owner_id}"),
                InlineKeyboardButton(text="• بررسی اعضا", callback_data=f"gm:check_members:{owner_id}"),
            ],
            [InlineKeyboardButton(text="• خوش آمدگویی", callback_data=f"gm:welcome:{owner_id}")],
            [
                InlineKeyboardButton(text="• اسپم", callback_data=f"gm:spam:{owner_id}"),
                InlineKeyboardButton(text="• فلود", callback_data=f"gm:flood:{owner_id}"),
            ],
            [InlineKeyboardButton(text="• بازگشت به تنظیمات", callback_data=f"panel_settings:{owner_id}")],
        ]
    )


async def generate_anti_betrayal_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_anti_betrayal_settings(chat_id)
    status_text = "✓" if settings["is_enabled"] else "✘"
    mode_text = AB_MODES[settings["mode"]]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• حالت ضد خیانت : {status_text}",
                    callback_data=f"toggle_ab_setting:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• وضعیت ضد خیانت : {mode_text}",
                    callback_data=f"toggle_ab_setting:mode:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• زمان ضد خیانت : {settings['timeframe_minutes']} دقیقه",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_ab_time:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_ab_time:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_ab_time:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_ab_time:5:{owner_id}"),
            ],
            [
                InlineKeyboardButton(
                    text=f"• حساسیت ضد خیانت : {settings['sensitivity']}", callback_data="noop"
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_ab_sensitivity:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_ab_sensitivity:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_ab_sensitivity:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_ab_sensitivity:5:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )


async def generate_anti_theft_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_anti_theft_settings(chat_id)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• حالت ضد ممبر دزدی: {'✓' if settings.get('is_enabled') else '✘'}",
                    callback_data=f"toggle_at_setting:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• اعلام در گروه: {'✓' if settings.get('announce_in_group') else '✘'}",
                    callback_data=f"toggle_at_setting:announce_in_group:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )


async def generate_tabchi_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_tabchi_settings(chat_id)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• حالت ضد تبچی : {'✓' if settings['is_enabled'] else '✘'}",
                    callback_data=f"toggle_tabchi_setting:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• وضعیت ضد تبچی : {TABCHI_MODES[settings['mode']]}",
                    callback_data=f"change_tabchi_mode:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• مجازات تبچی : {TABCHI_PUNISHMENTS[settings['punishment_action']]}",
                    callback_data=f"change_tabchi_punishment:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• حذف خودکار پیام : {settings['delete_notification_delay']} ثانیه",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_tabchi_delay:-10:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_tabchi_delay:-5:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_tabchi_delay:5:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_tabchi_delay:10:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )


async def generate_auto_cleanup_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_auto_cleanup_settings(chat_id)
    now_hm = now_in_tz().strftime("%H:%M")
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"• حالت پاکسازی خودکار: {'✓' if settings['is_enabled'] else '✘'}",
                callback_data=f"toggle_ac_status:{owner_id}",
            )
        ]
    ]
    for i in range(1, 6):
        time_str = settings.get(f"schedule_{i}")
        if time_str:
            day_hint = "(امروز)" if time_str > now_hm else "(فردا)"
            display_text = f"{time_str} {day_hint} 🗑"
            cb = f"set_ac_schedule:{i}:clear:{owner_id}"
        else:
            display_text = "تنظیم نشده !"
            cb = f"set_ac_schedule:{i}:set:{owner_id}"
        rows.append([InlineKeyboardButton(text=f"• نوبت {SLOT_NUM_FA[i]} : {display_text}", callback_data=cb)])
    rows.append([InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def generate_auto_lock_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_auto_lock_settings(chat_id)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• حالت قفل خودکار : {'✓' if settings['is_enabled'] else '✘'}",
                    callback_data=f"toggle_al_setting:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• ساعت قفل : {settings.get('lock_time') or 'تنظیم نشده !'}",
                    callback_data=f"set_al_time:lock_time:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• ساعت باز شدن : {settings.get('unlock_time') or 'تنظیم نشده !'}",
                    callback_data=f"set_al_time:unlock_time:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• خاموشی مطلق : {'✓' if settings['absolute_mute'] else '✘'}",
                    callback_data=f"toggle_al_setting:absolute_mute:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text="باز کردن گروه (دستی)", callback_data=f"manual_unlock:{owner_id}")],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )


async def generate_auto_post_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_auto_post_settings(chat_id)
    now_hm = now_in_tz().strftime("%H:%M")
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"• حالت پست خودکار: {'✓' if settings['is_enabled'] else '✘'}",
                callback_data=f"toggle_ap_status:{owner_id}",
            )
        ]
    ]
    for i in range(1, 6):
        time_str = settings.get(f"schedule_{i}")
        post_ref = settings.get(f"post_ref_{i}")
        if time_str and post_ref:
            day_hint = "(امروز)" if time_str > now_hm else "(فردا)"
            display_text = f"{time_str} {day_hint} 📮"
            cb = f"set_ap_schedule:{i}:clear:{owner_id}"
        else:
            display_text = "تنظیم نشده !"
            cb = f"set_ap_schedule:{i}:set:{owner_id}"
        rows.append([InlineKeyboardButton(text=f"• نوبت {SLOT_NUM_FA[i]} : {display_text}", callback_data=cb)])
    rows.append([InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def generate_forced_join_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_forced_join_settings(chat_id)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"• وضعیت اجبار حضور : {'✓' if settings['is_enabled'] else '✘'}",
                callback_data=f"toggle_fj_setting:is_enabled:{owner_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text=f"• مشخص کردن جوین : {FJ_MODES[settings['join_target_mode']]}",
                callback_data=f"change_fj_mode:{owner_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text=f"• مقصد جوین : {settings['target_channel_id'] or 'تنظیم نشده'}",
                callback_data=f"set_fj_channel:{owner_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text=f"• متن پیام : {FJ_MESSAGE_MODES[settings['message_mode']]}",
                callback_data=f"toggle_fj_setting:message_mode:{owner_id}",
            )
        ],
    ]
    if settings["message_mode"] == 1:
        rows.append(
            [InlineKeyboardButton(text="ست کردن متن اجبار", callback_data=f"set_fj_text:{owner_id}")]
        )
    rows.extend(
        [
            [
                InlineKeyboardButton(
                    text=f"• حذف خودکار پیام : {settings['delete_delay_seconds']} ثانیه",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_fj_delay:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_fj_delay:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_fj_delay:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_fj_delay:5:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def generate_forced_add_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_forced_add_settings(chat_id)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"• حالت اجبار عضویت : {'✓' if settings['is_enabled'] else '✘'}",
                callback_data=f"toggle_fa_setting:is_enabled:{owner_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text=f"• وضعیت اجبار عضویت : {FA_MODES[settings['target_users_mode']]}",
                callback_data=f"change_fa_mode:{owner_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text=f"• تعداد اجبار عضویت : {settings['add_count']}", callback_data="noop"
            )
        ],
        [
            InlineKeyboardButton(text="≪≪", callback_data=f"change_fa_count:-5:{owner_id}"),
            InlineKeyboardButton(text="≪", callback_data=f"change_fa_count:-1:{owner_id}"),
            InlineKeyboardButton(text="≫", callback_data=f"change_fa_count:1:{owner_id}"),
            InlineKeyboardButton(text="≫≫", callback_data=f"change_fa_count:5:{owner_id}"),
        ],
        [
            InlineKeyboardButton(
                text=f"• متن پیام : {FA_MESSAGE_MODES[settings['message_mode']]}",
                callback_data=f"toggle_fa_setting:message_mode:{owner_id}",
            )
        ],
    ]
    if settings["message_mode"] == 1:
        rows.append(
            [InlineKeyboardButton(text="ست کردن متن شخصی", callback_data=f"set_fa_text:{owner_id}")]
        )
    rows.extend(
        [
            [
                InlineKeyboardButton(
                    text=f"• حذف خودکار پیام : {settings['delete_delay_seconds']} ثانیه",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_fa_delay:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_fa_delay:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_fa_delay:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_fa_delay:5:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def generate_limit_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_limit_settings(chat_id)
    timeframe_text = format_time_limit(settings["timeframe_seconds"])
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• حالت لیمیت : {'✓' if settings['is_enabled'] else '✘'}",
                    callback_data=f"toggle_limit_setting:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• وضعیت لیمیت : {LIMIT_TARGETS[settings['limit_target']]}",
                    callback_data=f"toggle_limit_setting:limit_target:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• حساسیت لیمیت کاربران : {settings['message_limit']}",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_limit_msg:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_limit_msg:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_limit_msg:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_limit_msg:5:{owner_id}"),
            ],
            [
                InlineKeyboardButton(
                    text=f"• زمان لیمیت کاربران : {timeframe_text}", callback_data="noop"
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_limit_time:-86400:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_limit_time:-3600:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_limit_time:3600:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_limit_time:86400:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )


async def generate_strict_mode_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_strict_mode_settings(chat_id)
    mute_mins = max(1, settings["mute_duration_seconds"] // 60)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• حالت سختگیرانه : {'✓' if settings['is_enabled'] else '✘'}",
                    callback_data=f"toggle_strict:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• مجازات سختگیرانه : {STRICT_PUNISHMENTS[settings['punishment_action']]}",
                    callback_data=f"change_strict_punish:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text=f"• مدت سکوت : {mute_mins} دقیقه", callback_data="noop")],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_strict_mute:-30:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_strict_mute:-5:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_strict_mute:5:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_strict_mute:30:{owner_id}"),
            ],
            [
                InlineKeyboardButton(
                    text=f"• حذف خودکار اخطار : {'✓' if settings['auto_delete_notification'] else '✘'}",
                    callback_data=f"toggle_strict:auto_delete_notification:{owner_id}",
                )
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )


async def generate_verification_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_member_verification_settings(chat_id)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• بررسی اعضا (کپچا) : {'✓' if settings['is_enabled'] else '✘'}",
                    callback_data=f"toggle_verify:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• نوع تایید : {VERIFICATION_MODES[settings['verification_mode']]}",
                    callback_data=f"change_verify_mode:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• زمان حذف کپچا : {settings['captcha_delete_delay']} ثانیه",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_verify_delay:-30:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_verify_delay:-10:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_verify_delay:10:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_verify_delay:30:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )


async def generate_welcome_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_welcome_settings(chat_id)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=f"• خوش آمدگویی : {'✓' if settings['is_enabled'] else '✘'}",
                callback_data=f"toggle_welcome:is_enabled:{owner_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text=f"• متن خوش آمدگویی : {WELCOME_MESSAGE_MODES[settings['message_mode']]}",
                callback_data=f"toggle_welcome:message_mode:{owner_id}",
            )
        ],
    ]
    if settings["message_mode"] == 1:
        rows.append(
            [InlineKeyboardButton(text="ست کردن متن خوش آمدگویی", callback_data=f"set_welcome_text:{owner_id}")]
        )
    rows.extend(
        [
            [
                InlineKeyboardButton(
                    text=f"• حذف خودکار خوش آمدگویی : {'✓' if settings['auto_delete'] else '✘'}",
                    callback_data=f"toggle_welcome:auto_delete:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• زمان حذف : {settings['delete_delay_seconds']} ثانیه",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_welcome_delay:-10:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_welcome_delay:-5:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_welcome_delay:5:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_welcome_delay:10:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def generate_flood_keyboard(chat_id: int, owner_id: int) -> InlineKeyboardMarkup:
    settings = await get_flood_settings(chat_id)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"• وضعیت ضد فلود : {'✓' if settings['is_enabled'] else '✘'}",
                    callback_data=f"toggle_flood:is_enabled:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• مجازات فلود : {FLOOD_PUNISHMENTS[settings['punishment_action']]}",
                    callback_data=f"change_flood_punish:{owner_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"• حداکثر پیام رگباری : {settings['max_messages']}", callback_data="noop"
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_flood_msgs:-2:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_flood_msgs:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_flood_msgs:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_flood_msgs:2:{owner_id}"),
            ],
            [
                InlineKeyboardButton(
                    text=f"• بازه زمانی فلود : {settings['time_window_seconds']} ثانیه",
                    callback_data="noop",
                )
            ],
            [
                InlineKeyboardButton(text="≪≪", callback_data=f"change_flood_win:-5:{owner_id}"),
                InlineKeyboardButton(text="≪", callback_data=f"change_flood_win:-1:{owner_id}"),
                InlineKeyboardButton(text="≫", callback_data=f"change_flood_win:1:{owner_id}"),
                InlineKeyboardButton(text="≫≫", callback_data=f"change_flood_win:5:{owner_id}"),
            ],
            [InlineKeyboardButton(text="برگشت ◄", callback_data=f"panel_group_mode:{owner_id}")],
        ]
    )
