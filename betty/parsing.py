"""Reading phone numbers and dates out of free-form texts."""
from __future__ import annotations

import re
from datetime import datetime, time
from typing import Optional
from zoneinfo import ZoneInfo

import dateparser

# A date with no time, like "Dec 15", gets these times (guesses, shown to the user to confirm).
DEFAULT_DEADLINE_TIME = time(23, 59)  # last moment of that day
DEFAULT_RESOLVE_TIME = time(18, 0)    # early evening, after most games and events finish

_TIME_HINT = re.compile(
    r"\d\s*(am|pm|a\.m\.|p\.m\.)|\d:\d|\b(noon|midnight|morning|afternoon|evening|tonight|now)\b"
    r"|\b(in \d+ (min|minute|hour|hr))",
    re.IGNORECASE,
)


def normalize_phone(text: str) -> Optional[str]:
    """Turn a typed US phone number into E.164 form (+15551234567)."""
    text = text.strip()
    has_plus = text.startswith("+")
    digits = re.sub(r"\D", "", text)
    if has_plus and 8 <= len(digits) <= 15:
        return "+" + digits
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+" + digits
    return None


def parse_when(text: str, now: datetime, tz_name: str, default_time: time) -> Optional[datetime]:
    """Parse a date like "Sunday 9pm", "Dec 15" or "tomorrow" as a future time in tz_name.

    Returns an aware datetime, or None if the text isn't a date.
    """
    tz = ZoneInfo(tz_name)
    local_now = now.astimezone(tz).replace(tzinfo=None)
    parsed = dateparser.parse(
        text,
        settings={
            "PREFER_DATES_FROM": "future",
            "TIMEZONE": tz_name,
            "RETURN_AS_TIMEZONE_AWARE": True,
            "RELATIVE_BASE": local_now,
        },
    )
    if parsed is None:
        return None
    parsed = parsed.astimezone(tz)
    if parsed.time() == time(0, 0) and not _TIME_HINT.search(text):
        parsed = datetime.combine(parsed.date(), default_time, tzinfo=tz)
    return parsed


def format_when(dt: datetime, tz_name: str) -> str:
    """Short, friendly time for a text message, e.g. "Sun Dec 6, 9:00 PM"."""
    local = dt.astimezone(ZoneInfo(tz_name))
    hour = local.strftime("%I").lstrip("0")
    return f"{local.strftime('%a %b')} {local.day}, {hour}:{local.strftime('%M %p')}"
