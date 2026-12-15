"""Campus timezone helpers and duration/clock formatting utilities."""

import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from xattendo_widget.constants import CAMPUS_TIMEZONE


def campus_zone() -> ZoneInfo:
    return ZoneInfo(CAMPUS_TIMEZONE)


def campus_now(now: Optional[datetime.datetime] = None) -> datetime.datetime:
    if now is None:
        return datetime.datetime.now(campus_zone())
    if now.tzinfo is None:
        return now.replace(tzinfo=campus_zone())
    return now.astimezone(campus_zone())


def campus_today(now: Optional[datetime.datetime] = None) -> datetime.date:
    return campus_now(now).date()


def format_hm(seconds: Optional[float]) -> str:
    if seconds is None:
        return '—'
    val = max(0, int(seconds))
    if val < 3600:
        return f'{val // 60}m'
    hours = val // 3600
    minutes = (val % 3600) // 60
    return f'{hours}h {minutes:02d}m'


def format_hms(seconds: Optional[float]) -> str:
    if seconds is None:
        return '--:--:--'
    val = max(0, int(seconds))
    hours = val // 3600
    minutes = (val % 3600) // 60
    secs = val % 60
    return f'{hours:02d}:{minutes:02d}:{secs:02d}'


def format_dec_hours(seconds: Optional[float]) -> str:
    if seconds is None:
        return '—'
    val = max(0.0, float(seconds))
    if val < 3600.0:
        return f'{int(val) // 60}m'
    return f'{val / 3600.0:.2f}h'


def format_compact_hours(seconds: Optional[float]) -> str:
    if seconds is None:
        return '—'
    text = format_hm(seconds)
    return text[:-4] if text.endswith(' 00m') else text


def format_eta_clock(now_ts: float, remaining_seconds: float) -> str:
    """Return local campus HH:MM clock time when remaining_seconds will be reached."""
    target_dt = campus_now(datetime.datetime.fromtimestamp(now_ts, campus_zone())) + datetime.timedelta(
        seconds=max(0.0, float(remaining_seconds))
    )
    return target_dt.strftime('%H:%M')

