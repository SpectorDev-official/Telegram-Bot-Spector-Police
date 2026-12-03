"""Static domain constants, lock catalogs, and limits."""

LOCK_ACTIONS = ["غیرفعال", "حذف پیام", "مسدود", "اخطار", "سکوت"]

ACTION_DESCRIPTIONS = {
    "حذف پیام": "پیام شما حذف گردید",
    "مسدود": "شما از گروه مسدود شدید",
    "اخطار": "به شما اخطار داده شد",
    "سکوت": "شما در گروه سکوت شدید",
}

WARNING_ACTIONS = ["بی صدا", "اخراج", "مسدود"]
SPAM_PUNISHMENTS = ["بی صدا", "اخراج", "مسدود"]
STRICT_PUNISHMENTS = ["بی صدا", "اخراج", "مسدود"]
FLOOD_PUNISHMENTS = ["بی صدا", "اخراج", "مسدود"]
VERIFICATION_MODES = ["دکمه تایید", "کپچا عددی"]

MIN_WARNINGS = 2
MIN_SPAM_VIOLATIONS = 2
MIN_TEMP_MEDIA_DURATION = 1
MIN_BOT_MSG_DELAY = 10
MIN_FJ_DELAY = 5
MIN_FA_DELAY = 5
MIN_FA_ADDS = 1
MIN_TABCHI_MSG_DELAY = 10
MIN_LIMIT_MESSAGES = 1
MIN_LIMIT_TIMEFRAME = 60
MIN_AB_SENSITIVITY = 2
MIN_AB_TIMEFRAME = 1
MIN_FLOOD_MESSAGES = 2
MIN_FLOOD_WINDOW = 3
MIN_STRICT_MUTE_MINUTES = 1
MIN_CAPTCHA_DELAY = 30
MIN_WELCOME_DELAY = 10

NOTIFICATION_COOLDOWN_SECONDS = 30
DUPLICATE_WINDOW_SECONDS = 120

AB_MODES = ["هوشمند", "مطلق"]
TABCHI_MODES = ["متوسط", "سخت", "خیلی سخت"]
TABCHI_PUNISHMENTS = ["سکوت", "مسدود"]
FJ_MODES = ["فقط کاربران", "همه", "فقط مدیران"]
FJ_MESSAGE_MODES = ["پیشفرض", "دستی"]
FA_MODES = ["جدید", "همه"]
FA_MESSAGE_MODES = ["پیشفرض", "شخصی"]
WELCOME_MESSAGE_MODES = ["پیشفرض", "شخصی"]
LIMIT_TARGETS = ["کاربران", "همه"]

SWEAR_WORDS = [
    "کیر", "کص", "کس", "کون", "جنده", "ننتو", "گاییدم", "مادرجنده", "کصکش",
    "کص ننه", "کصننه", "کص ننت", "کصننت",
]

TEMP_MEDIA_TYPES = {
    "photo": {"name": "عکس"},
    "gif": {"name": "گیف"},
    "sticker": {"name": "استیکر"},
    "video": {"name": "فیلم"},
    "voice": {"name": "ویس"},
    "audio": {"name": "موزیک"},
    "video_note": {"name": "فیلم سلفی"},
    "document": {"name": "فایل"},
}

TEMP_MEDIA_PAGES = [
    ["photo", "gif", "sticker", "video", "voice", "audio", "video_note", "document"]
]

LOCKS_PAGES = [
    [
        {"name": "لینک", "key": "link"},
        {"name": "سرویس تلگرام", "key": "service_msg"},
        {"name": "تگ", "key": "tag"},
        {"name": "هشتگ", "key": "hashtag"},
        {"name": "صفحات وب", "key": "webpage"},
        {"name": "نظرسنجی", "key": "poll"},
        {"name": "ایموجی", "key": "emoji"},
        {"name": "اسپویلر", "key": "spoiler"},
    ],
    [
        {"name": "فروارد", "key": "forward"},
        {"name": "ریپلای", "key": "reply"},
        {"name": "پست از کانال", "key": "channel_post"},
        {"name": "پست تکراری", "key": "duplicate_post"},
        {"name": "انگلیسی", "key": "english"},
        {"name": "فارسی", "key": "persian"},
        {"name": "فحش", "key": "swear_words"},
    ],
    [
        {"name": "ورود ربات", "key": "bot_join"},
        {"name": "اضافه کردن ربات", "key": "add_bot"},
        {"name": "اینلاین", "key": "inline"},
        {"name": "فونت", "key": "font"},
        {"name": "منشن", "key": "mention"},
        {"name": "ویرایش پیام", "key": "edit_message"},
        {"name": "ویرایش رسانه", "key": "edit_media"},
        {"name": "سنجاق", "key": "pin"},
    ],
    [
        {"name": "ارسال بازی", "key": "game"},
        {"name": "ورود عضو", "key": "member_join"},
        {"name": "کامنت", "key": "comment"},
        {"name": "استوری", "key": "story"},
        {"name": "کاستوم ایموجی", "key": "custom_emoji"},
    ],
    [],
]

MEDIA_LOCKS_PAGES = [
    [
        {"name": "رسانه", "key": "media"},
        {"name": "متن", "key": "text"},
        {"name": "ویس", "key": "voice"},
        {"name": "موزیک", "key": "audio"},
        {"name": "فیلم", "key": "video"},
        {"name": "فیلم سلفی", "key": "video_note"},
    ],
    [
        {"name": "استیکر", "key": "sticker"},
        {"name": "استیکر متحرک", "key": "animated_sticker"},
        {"name": "گیف", "key": "animation"},
        {"name": "عکس", "key": "photo"},
        {"name": "فایل", "key": "document"},
        {"name": "موقعیت مکانی", "key": "location"},
        {"name": "مخاطب", "key": "contact"},
    ],
]

MEDIA_CONTENT_LOCK_KEYS = (
    "voice", "audio", "video", "video_note", "animation", "photo", "document", "sticker"
)

ENTITY_LOCK_MAP = {
    "url": ("link", "لینک"),
    "text_link": ("webpage", "صفحه وب"),
    "mention": ("tag", "تگ"),
    "text_mention": ("mention", "منشن"),
    "hashtag": ("hashtag", "هشتگ"),
    "spoiler": ("spoiler", "اسپویلر"),
    "custom_emoji": ("custom_emoji", "کاستوم ایموجی"),
    "bold": ("font", "فونت"),
    "italic": ("font", "فونت"),
    "underline": ("font", "فونت"),
    "strikethrough": ("font", "فونت"),
    "code": ("font", "فونت"),
    "pre": ("font", "فونت"),
}

SLOT_NUM_FA = {1: "یک", 2: "دو", 3: "سه", 4: "چهار", 5: "پنج"}
