"""Time formatting, HH:MM validation, and timezone helpers."""

from __future__ import annotations

import re
from datetime import datetime

import pytz

TIME_PATTERN = re.compile(r"^(2[0-3]|[01]?[0-9]):([0-5]?[0-9])$")


def now_in_tz(tz_name: str = "Asia/Tehran") -> datetime:
    """Return timezone-aware current datetime in configured zone."""
    return datetime.now(pytz.timezone(tz_name))


def parse_and_normalize_hhmm(raw_text: str | None) -> str | None:
    """Validate and zero-pad an HH:MM time string (e.g. '8:05' -> '08:05')."""
    if not raw_text:
        return None
    match = TIME_PATTERN.match(raw_text.strip())
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    return f"{hour:02d}:{minute:02d}"


def format_time_limit(seconds: int) -> str:
    """Format a duration in seconds into exact composite Persian units."""
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60

    parts: list[str] = []
    if days:
        parts.append(f"{days} روز")
    if hours:
        parts.append(f"{hours} ساعت")
    if minutes and not days:
        parts.append(f"{minutes} دقیقه")
    if not parts:
        return f"{seconds} ثانیه" if seconds < 60 else "0 دقیقه"
    return " و ".join(parts)
