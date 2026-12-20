"""Attendo period bounds, interval merging, and attendance progress calculations."""

import datetime
import math
from typing import Iterable, List, Optional, Tuple

from xattendo_widget.constants import (
    ATTENDANCE_ROUNDING_OFFSET_SECONDS,
    DEFAULT_PERIOD_TARGET_HOURS,
    MAX_PERIOD_TARGET_HOURS,
    MIN_PERIOD_TARGET_HOURS,
)
from xattendo_widget.core import formatting
from xattendo_widget.core.formatting import campus_now, campus_zone
from xattendo_widget.models import (
    AttendanceDay,
    AttendancePeriod,
    GoalProgress,
    LinkedAccountsState,
    LocalTrackerSnapshot,
)


def attendo_period_bounds(
    now_dt: Optional[datetime.datetime] = None,
    start_weekday: int = 0,
) -> Tuple[datetime.date, datetime.date]:
    """Return (start_date, end_date) for the 7-day period containing now_dt starting on start_weekday (0=Mon..6=Sun)."""
    cur = campus_now(now_dt).date()
    wd = int(start_weekday) % 7
    days_since_start = (cur.weekday() - wd) % 7
    start_d = cur - datetime.timedelta(days=days_since_start)
    end_d = start_d + datetime.timedelta(days=6)
    return (start_d, end_d)


def _parse_iso_date_prefix(raw: str) -> Optional[datetime.date]:
    if not raw or len(raw.strip()) < 10:
        return None
    try:
        return datetime.date.fromisoformat(raw.strip()[:10])
    except ValueError:
        return None


def resolve_period_bounds(
    now_dt: Optional[datetime.datetime] = None,
    linked: Optional[LinkedAccountsState] = None,
    period_start_weekday: Optional[int] = None,
    cached_period_start: str = "",
    cached_period_end: str = "",
) -> Tuple[datetime.date, datetime.date]:
    """Resolve the user's active 7-day Attendo period bounds without hardcoding a global weekday."""
    cur_dt = campus_now(now_dt)
    today = cur_dt.date()

    if linked and linked.attendo_linked:
        if linked.current_period is not None:
            s = _parse_iso_date_prefix(linked.current_period.start)
            e = _parse_iso_date_prefix(linked.current_period.end)
            if s is not None and e is not None and e >= s:
                return (s, e)
        if linked.previous_period is not None:
            prev_e = _parse_iso_date_prefix(linked.previous_period.end)
            if prev_e is not None:
                next_start = prev_e + datetime.timedelta(days=1)
                while next_start + datetime.timedelta(days=6) < today:
                    next_start += datetime.timedelta(days=7)
                return (next_start, next_start + datetime.timedelta(days=6))

    if (
        period_start_weekday is not None
        and not isinstance(period_start_weekday, bool)
        and 0 <= period_start_weekday <= 6
    ):
        return attendo_period_bounds(cur_dt, start_weekday=period_start_weekday)

    cs = _parse_iso_date_prefix(cached_period_start)
    ce = _parse_iso_date_prefix(cached_period_end)
    if cs is not None and ce is not None and ce >= cs:
        if cs <= today <= ce:
            return (cs, ce)
        if today > ce:
            next_start = ce + datetime.timedelta(days=1)
            while next_start + datetime.timedelta(days=6) < today:
                next_start += datetime.timedelta(days=7)
            return (next_start, next_start + datetime.timedelta(days=6))
        return attendo_period_bounds(cur_dt, start_weekday=cs.weekday())

    return attendo_period_bounds(cur_dt, start_weekday=0)


def calculate_goal_progress(
    logged_seconds: Optional[float],
    daily_target_seconds: Optional[float],
) -> GoalProgress:
    """Compute progress toward daily target using 1337 Attendo's 35-minute rounding rule."""
    if daily_target_seconds is None or daily_target_seconds < 0:
        return GoalProgress(
            target_seconds=None,
            required_seconds=None,
            remaining_seconds=None,
            minutes_left=None,
            percent=None,
            reached=False,
        )

    required = max(
        0.0, float(daily_target_seconds) - ATTENDANCE_ROUNDING_OFFSET_SECONDS
    )
    if logged_seconds is None:
        return GoalProgress(
            target_seconds=float(daily_target_seconds),
            required_seconds=required,
            remaining_seconds=None,
            minutes_left=None,
            percent=None,
            reached=False,
        )

    logged = max(0.0, float(logged_seconds))
    remaining = max(0.0, required - logged)
    minutes_left = math.ceil(remaining / 60.0)
    reached = minutes_left == 0
    if reached:
        percent = 100
    elif required > 0:
        percent = min(99, max(0, math.floor(100.0 * logged / required)))
    else:
        percent = 100

    return GoalProgress(
        target_seconds=float(daily_target_seconds),
        required_seconds=required,
        remaining_seconds=remaining,
        minutes_left=minutes_left,
        percent=percent,
        reached=reached,
    )


def calculate_expected_recorded_hours(logged_seconds: Optional[float]) -> Optional[int]:
    """Compute expected integer recorded hours under the 35-minute rounding rule."""
    if logged_seconds is None or logged_seconds < 0:
        return None
    return math.floor(
        (float(logged_seconds) + ATTENDANCE_ROUNDING_OFFSET_SECONDS) / 3600.0
    )


def clip_and_merge_intervals(
    intervals: Iterable[Tuple[float, Optional[float]]],
    start_ts: float,
    end_ts: float,
) -> List[Tuple[float, float]]:
    """Clip intervals to [start_ts, end_ts] and merge overlapping ranges."""
    clipped: List[Tuple[float, float]] = []
    for raw_start, raw_end in intervals:
        eff_end = end_ts if raw_end is None else min(float(raw_end), end_ts)
        lo = max(float(raw_start), start_ts)
        hi = min(eff_end, end_ts)
        if hi > lo:
            clipped.append((lo, hi))

    merged: List[Tuple[float, float]] = []
    for a, b in sorted(clipped):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def resolve_effective_period_target(
    user_period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
    linked: Optional[LinkedAccountsState] = None,
) -> Tuple[float, float]:
    """Return (effective_target_hours, attendo_min_hours) enforcing >= 30h hard floor."""
    attendo_min = float(MIN_PERIOD_TARGET_HOURS)
    if (
        linked
        and linked.attendo_linked
        and linked.target_hours
        and linked.target_hours > 0
    ):
        attendo_min = max(attendo_min, float(linked.target_hours))
    try:
        raw_user = float(user_period_target_hours or DEFAULT_PERIOD_TARGET_HOURS)
    except (TypeError, ValueError):
        raw_user = float(DEFAULT_PERIOD_TARGET_HOURS)
    effective = max(attendo_min, min(float(MAX_PERIOD_TARGET_HOURS), raw_user))
    return (effective, attendo_min)


def merge_period_progress(
    local_period_sec: float,
    local_today_sec: float,
    linked: Optional[LinkedAccountsState],
    fallback_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
    default_start: str = "",
    default_end: str = "",
    today_iso: Optional[str] = None,
) -> Tuple[float, float, str, str, float, float]:
    """Fuse local session period seconds with linked Attendo period data.

    Returns (period_net_sec, target_hours, start_str, end_str, pct, left_hours).
    """
    t_iso = today_iso or formatting.campus_today().isoformat()
    target_h, _attendo_min = resolve_effective_period_target(
        fallback_target_hours, linked
    )
    start_str = default_start
    end_str = default_end
    net_sec = max(0.0, float(local_period_sec))

    if linked and linked.attendo_linked and linked.current_period is not None:
        cp = linked.current_period
        start_str = cp.start or start_str
        end_str = cp.end or end_str
        if cp.days:
            prior_sec = sum(d.hours for d in cp.days if d.date[:10] < t_iso) * 3600.0
        else:
            prior_sec = max(0.0, float(cp.total)) * 3600.0
        today_attendo_sec = max(
            float(local_today_sec),
            float(linked.attendo_recorded_today_seconds or 0.0),
        )
        fused = prior_sec + today_attendo_sec
        net_sec = max(cp.total * 3600.0, fused)

    hours = net_sec / 3600.0
    pct = min(100.0, (hours / target_h) * 100.0) if target_h > 0 else 0.0
    left_h = max(0.0, target_h - hours)
    return (net_sec, target_h, start_str, end_str, pct, left_h)


def compute_effective_today_metrics(
    local: LocalTrackerSnapshot,
    linked: Optional[LinkedAccountsState],
    now_ts: Optional[float] = None,
) -> Tuple[float, float, float]:
    """Fuse today's local unlocked tracking with Attendo's official net recorded hours.

    Both 42 Intra (`intra_today_seconds`) and Attendo's `todayHoursEstimation`
    (`attendo_live_seconds`) report GROSS time including screen-lock intervals, so
    neither is allowed to inflate today's active net time. Only `attendo_recorded_today_seconds`
    (`todayHours`, official net from closed sessions excluding locks) is combined with
    the current open session's unlocked time when local history is incomplete.

    Returns (today_net_sec, today_gross_sec, today_locked_sec).
    """
    locked = max(0.0, float(local.today.locked_seconds))
    local_net = max(0.0, float(local.today.net_seconds))
    local_gross = max(0.0, float(local.today.gross_seconds))

    if local.today_calibrated:
        return (local_net, max(local_gross, local_net + locked), locked)

    net = local_net
    if (
        linked
        and linked.attendo_linked
        and linked.attendo_recorded_today_seconds is not None
    ):
        recorded_net = max(0.0, float(linked.attendo_recorded_today_seconds))
        cur = local.current_session
        cur_open_net = (
            min(local_net, max(0.0, float(cur.net_sec)))
            if (cur is not None and cur.live)
            else 0.0
        )
        net = max(net, recorded_net + cur_open_net)

    gross = max(local_gross, net + locked)
    return (net, gross, locked)


def compute_current_period_day(
    local: LocalTrackerSnapshot,
    linked: Optional[LinkedAccountsState],
    today_iso: Optional[str] = None,
) -> Tuple[int, int, bool]:
    """Return (current_day_1based, total_days=7, today_counted) for the active period."""
    t_iso = today_iso or formatting.campus_today().isoformat()
    today_date = datetime.date.fromisoformat(t_iso)
    total_days = 7

    if linked and linked.attendo_linked and linked.current_period is not None:
        cp = linked.current_period
        if cp.days:
            prior_counted = sum(1 for d in cp.days if d.date[:10] < t_iso and d.counted)
            today_counted = any(d.date[:10] == t_iso and d.counted for d in cp.days)
            current_day = max(1, min(total_days, prior_counted + 1))
            return (current_day, total_days, today_counted)
        p_start = _parse_iso_date_prefix(cp.start)
        if p_start is not None:
            current_day = max(1, min(total_days, (today_date - p_start).days + 1))
            return (current_day, total_days, False)
        return (1, total_days, False)

    try:
        p_start = (
            datetime.date.fromisoformat(local.period_start[:10])
            if local.period_start
            else attendo_period_bounds(
                campus_now(datetime.datetime.combine(today_date, datetime.time(12, 0)))
            )[0]
        )
    except ValueError:
        p_start = attendo_period_bounds(
            campus_now(datetime.datetime.combine(today_date, datetime.time(12, 0)))
        )[0]
    current_day = max(1, min(total_days, (today_date - p_start).days + 1))
    return (current_day, total_days, False)
