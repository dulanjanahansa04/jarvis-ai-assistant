"""Timezone-aware clock for JARVIS.

Dulanjan is in Dubai but the cloud server runs on UTC, so plain
datetime.now() told him 1:09 AM when Dubai was 5:10 AM
(2026-12-26 screenshot). Time/date replies now use JARVIS_TZ
(default Asia/Dubai).

Python 3.8 has no zoneinfo and tzdata may be missing, so known
fixed-offset zones (Dubai has no DST) fall back to a fixed offset.
"""

import os
import re
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python 3.8
    ZoneInfo = None

DEFAULT_TZ = "Asia/Dubai"

# Fixed offsets for zones without daylight saving (fallback when
# zoneinfo/tzdata is unavailable).
_FIXED_OFFSETS = {
    "Asia/Dubai": timedelta(hours=4),
    "Asia/Colombo": timedelta(hours=5, minutes=30),
    "Asia/Kolkata": timedelta(hours=5, minutes=30),
    "Asia/Karachi": timedelta(hours=5),
    "Asia/Singapore": timedelta(hours=8),
    "UTC": timedelta(0),
    "Etc/UTC": timedelta(0),
}

# Friendly place names per language: (Sinhala script, Singlish/English)
_PLACE_NAMES = {
    "Asia/Dubai": ("ඩුබායි", "Dubai"),
    "Asia/Colombo": ("ශ්‍රී ලංකාව", "Sri Lanka"),
    "Asia/Kolkata": ("ඉන්දියාව", "India"),
    "Asia/Karachi": ("පාකිස්ථානය", "Pakistan"),
    "Asia/Singapore": ("සිංගප්පූරුව", "Singapore"),
    "UTC": ("UTC", "UTC"),
    "Etc/UTC": ("UTC", "UTC"),
}


def tz_name():
    """Configured timezone name (JARVIS_TZ, default Asia/Dubai)."""
    return (os.environ.get("JARVIS_TZ") or DEFAULT_TZ).strip() \
        or DEFAULT_TZ


def _tzinfo(name):
    """tzinfo for name, or None to use the machine's local time."""
    if ZoneInfo is not None:
        try:
            return ZoneInfo(name)
        except Exception:
            pass  # no tzdata: fall through to fixed offsets
    if name in _FIXED_OFFSETS:
        return timezone(_FIXED_OFFSETS[name], name)
    match = re.match(r"UTC\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?$",
                     name, re.IGNORECASE)
    if match:
        sign = 1 if match.group(1) == "+" else -1
        offset = sign * timedelta(hours=int(match.group(2)),
                                  minutes=int(match.group(3) or 0))
        return timezone(offset, name)
    return None


def now(utc_now=None):
    """Current time in JARVIS_TZ. utc_now (aware) is for tests."""
    tz = _tzinfo(tz_name())
    if utc_now is not None:
        if utc_now.tzinfo is None:
            utc_now = utc_now.replace(tzinfo=timezone.utc)
        return utc_now.astimezone(tz) if tz else \
            utc_now.astimezone()
    if tz is not None:
        return datetime.now(tz)
    return datetime.now().astimezone()


def place(lang=None):
    """Friendly place name for the configured timezone."""
    name = tz_name()
    si, other = _PLACE_NAMES.get(
        name, (name.split("/")[-1].replace("_", " "),
               name.split("/")[-1].replace("_", " ")))
    return si if lang == "si" else other
