# Spector Group Management Bot (Spector Police)

ربات هوشمند مدیریت گروه تلگرام با پنل شیشه‌ای کامل، انواع قفل‌های اصلی و رسانه‌ای، ضد خیانت، ضد ممبردزد، ضد تبچی و زمان‌بندی خودکار؛ توسعه‌یافته برای تیم **SpectorDev**.

- **نویسنده:** [@SeniorAlfred](https://t.me/SeniorAlfred) | گیت‌هاب: [SeniorAlfred](https://github.com/SeniorAlfred)
- **دیباگ و مشارکت:** [@devhajmeti](https://t.me/devhajmeti) | گیت‌هاب: [MetixPro](https://github.com/MetixPro)
- **کانال تیم اسپکتور:** [https://t.me/SpectorDev](https://t.me/SpectorDev)
- **گروه پشتیبانی:** [https://t.me/SpectorDevGp](https://t.me/SpectorDevGp)

---

## امکانات اصلی

- **قفل‌های اصلی و رسانه‌ای:** کنترل لینک، فوروارد، ریپلای، پست کانال، پست تکراری، اینلاین، فونت، منشن، هشتگ، تگ، صفحات وب، نظرسنجی، ایموجی، اسپویلر، فحش، زبان فارسی/انگلیسی، عکس، فیلم، ویس، موزیک، استیکر و رسانه موقت زمان‌دار
- **حالت مدیریت:** تنظیم سطح دسترسی ادمین‌های گروه، حذف خودکار پیام ربات، حذف اعلانات تلگرام، و قفل تکرار تخلف (اسپم) با سیستم اخطار و مجازات خودکار
- **سیستم‌های حفاظتی و زمان‌بندی (حالت گروه):**
  - **ضد خیانت (`Anti-Betrayal`):** حالت هوشمند و مطلق برای عزل ادمین متخلف
  - **ضد ممبردزد (`Anti-Theft`):** حذف و مسدودسازی ارسال‌کنندگان لینک دعوت در متن و کپشن
  - **ضد تبچی (`Anti-Tabchi`):** شناسایی جهانی و محلی تبچی و پشتیبانی از گروه تله (`تنظیم تبچی`)
  - **پاکسازی خودکار و قفل خودکار:** ۵ نوبت پاکسازی زمان‌بندی‌شده و قفل/بازشدن خودکار به وقت تهران + باز کردن دستی و خاموشی مطلق
  - **پست خودکار:** ۵ نوبت ارسال پست زمان‌بندی‌شده
  - **اجبار حضور و عضویت (`Forced Join / Forced Add`):** کانال اجباری و اد اجباری برای اعضای جدید یا همه اعضا با پیام دلخواه
  - **لیمیت، فلود، سختگیرانه، خوش‌آمدگویی و بررسی اعضا (کپچا)**

---

## ساختار پروژه

```text
├── bot.py                         # نقطهٔ ورود اجرای ربات و راه‌اندازی زمان‌بندها
├── install.sh                     # اسکریپت نصب، مدیریت سرویس و بروزرسانی از گیت‌هاب
├── requirements.txt               # وابستگی‌های پایتون
├── VERSION                        # نسخه فعلی سورس
├── .env.example                   # نمونه تنظیمات متغیرهای محیطی
├── app/
│   ├── config.py                  # بارگذاری تنظیمات از محیط و فایل .env
│   ├── constants.py               # تعریف قفل‌ها، حالت‌ها و محدودیت‌ها
│   ├── texts.py                   # متن‌های فارسی ربات
│   ├── states.py                  # وضعیت‌های FSM دریافت ورودی
│   ├── runtime.py                 # کش و ردیاب‌های موقت زمان اجرا
│   ├── utils/                     # توابع کمکی زمان، دسترسی‌ها و پنل
│   ├── db/                        # اتصال MySQL/MariaDB، اسکیما و مخزن‌های دیتا
│   ├── keyboards/                 # سازنده‌های کیبورد شیشه‌ای
│   ├── services/                  # موتور اعمال قفل‌ها، پاکسازی و زمان‌بندها
│   └── handlers/                  # هندلرهای ماژولار بر پایه aiogram Router
└── tests/
    └── test_police_bot.py         # تست‌های خودکار واحد و رگرسیون
```

---

## نصب سریع روی سرور (لینوکس)

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/SpectorDev-official/Telegram-Bot-Spector-Police/main/install.sh)
```

یا نصب دستی:

```bash
git clone https://github.com/SpectorDev-official/Telegram-Bot-Spector-Police.git
cd Telegram-Bot-Spector-Police
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# مقادیر BOT_TOKEN و اطلاعات دیتابیس MySQL/MariaDB را در .env تنظیم کنید
.venv/bin/python bot.py
```

### مدیریت سرویس و بروزرسانی از گیت‌هاب

```bash
./install.sh status          # وضعیت ربات و سرویس
./install.sh logs            # مشاهده آخرین لاگ‌ها
./install.sh restart         # راه‌اندازی مجدد
./install.sh update --check  # بررسی نسخه جدید بدون تغییر فایل‌ها
./install.sh update          # دریافت آخرین نسخه از گیت‌هاب با حفظ .env
```

---

## مجوز

این پروژه تحت مجوز [MIT](LICENSE) منتشر شده است؛ حقوق معنوی متعلق به تیم **SpectorDev** می‌باشد.
