"""PV start and group install inline keyboards."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

main_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="دلایل انتخاب ما", callback_data="why_us")],
        [
            InlineKeyboardButton(text="تاریخچه ی تیم", callback_data="history"),
            InlineKeyboardButton(text="امکانات ربات", callback_data="features"),
        ],
        [InlineKeyboardButton(text="فرق ربات رایگان و اشتراکی", callback_data="diff")],
        [
            InlineKeyboardButton(text="کانال دستورات", url="https://t.me/OnyxShieldTm"),
            InlineKeyboardButton(text="گروه پشتیبانی", url="https://t.me/OnxAiTeamGp"),
        ],
        [InlineKeyboardButton(text="سازنده ی ربات", url="https://t.me/DevAlferd")],
    ]
)

install_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="گروه پشتیبانی", url="https://t.me/OnxAiTeamGp"),
            InlineKeyboardButton(text="کانال دستورات", url="https://t.me/OnyxShieldTm"),
        ]
    ]
)

back_to_start_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text=" بازگشت ", callback_data="back_to_start")]]
)
