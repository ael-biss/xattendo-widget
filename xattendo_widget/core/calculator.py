"""Pure calculation helpers for Xattendo logtime, Attendo period fusion, and simulation."""

import datetime
import math
from typing import Dict, Iterable, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from xattendo_widget.constants import (
    ATTENDANCE_ROUNDING_OFFSET_SECONDS,
    CAMPUS_TIMEZONE,
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_PERIOD_TARGET_HOURS,
    MAX_MANUAL_DAILY_TARGET_MINUTES,
    MAX_PERIOD_TARGET_HOURS,
    MIN_MANUAL_DAILY_TARGET_MINUTES,
    MIN_PERIOD_TARGET_HOURS,
)
from xattendo_widget.models import (
    AttendanceDay,
    AttendancePeriod,
    AutoDailyPlan,
    BonusDayEntry,
    DailyTargetProgress,
    GoalProgress,
    LinkedAccountsState,
    LocalTrackerSnapshot,
    LockPeriod,
    PeriodDaySlot,
    PeriodGoalsPlan,
    SessionRecord,
    WindowTotals,
)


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
    cached_period_start: str = '',
    cached_period_end: str = '',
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

    if period_start_weekday is not None and not isinstance(period_start_weekday, bool) and 0 <= period_start_weekday <= 6:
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

    required = max(0.0, float(daily_target_seconds) - ATTENDANCE_ROUNDING_OFFSET_SECONDS)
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
    return math.floor((float(logged_seconds) + ATTENDANCE_ROUNDING_OFFSET_SECONDS) / 3600.0)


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
    if linked and linked.attendo_linked and linked.target_hours and linked.target_hours > 0:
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
    default_start: str = '',
    default_end: str = '',
    today_iso: Optional[str] = None,
) -> Tuple[float, float, str, str, float, float]:
    """Fuse local session period seconds with linked Attendo period data.

    Returns (period_net_sec, target_hours, start_str, end_str, pct, left_hours).
    """
    t_iso = today_iso or campus_today().isoformat()
    target_h, _attendo_min = resolve_effective_period_target(fallback_target_hours, linked)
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
    """Fuse today's local session/locks with linked 42 Intra / Attendo totals.

    Returns (today_net_sec, today_gross_sec, today_locked_sec).
    """
    locked = max(0.0, float(local.today.locked_seconds))
    cur = local.current_session
    ts = now_ts if now_ts is not None else local.now_ts
    elapsed_since_sync = (
        max(0.0, min(ts - linked.fetched_at, 600.0))
        if (linked and linked.fetched_at > 0 and cur and cur.live)
        else 0.0
    )

    gross = max(0.0, float(local.today.gross_seconds))
    has_intra = bool(linked and linked.intra_linked and linked.intra_today_seconds is not None)
    if has_intra and linked is not None and linked.intra_today_seconds is not None:
        gross = max(gross, float(linked.intra_today_seconds) + elapsed_since_sync)
    elif linked and linked.attendo_linked and linked.attendo_live_seconds is not None:
        gross = max(gross, float(linked.attendo_live_seconds) + elapsed_since_sync)

    net = max(0.0, gross - locked)
    if (
        linked
        and linked.attendo_linked
        and linked.attendo_recorded_today_seconds is not None
        and not has_intra
    ):
        net = max(net, float(linked.attendo_recorded_today_seconds))
        gross = max(gross, net + locked)

    return (net, gross, locked)


def is_date_skipped(
    day: datetime.date,
    off_weekdays: Iterable[int] = (),
    skipped_dates: Iterable[str] = (),
    unskipped_dates: Iterable[str] = (),
) -> bool:
    """Return True if a calendar date is marked as a weekly off-day or explicit skipped date."""
    day_iso = day.isoformat()
    for raw in skipped_dates:
        if isinstance(raw, str) and raw.strip()[:10] == day_iso:
            return True
    for raw in unskipped_dates:
        if isinstance(raw, str) and raw.strip()[:10] == day_iso:
            return False
    off_wd = {w for w in off_weekdays if isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 6}
    if day.weekday() in off_wd:
        return True
    return False


def compute_period_skipped_indices(
    period_start: str,
    off_weekdays: Iterable[int] = (),
    skipped_dates: Iterable[str] = (),
    total_days: int = 7,
    unskipped_dates: Iterable[str] = (),
) -> Set[int]:
    """Return 0-based indices inside a 7-day period that are skipped as off-days."""
    start_d = _parse_iso_date_prefix(period_start)
    if start_d is None:
        return set()
    return {
        idx
        for idx in range(max(1, int(total_days)))
        if is_date_skipped(
            start_d + datetime.timedelta(days=idx),
            off_weekdays,
            skipped_dates,
            unskipped_dates,
        )
    }


def min_working_days_for_hours(hours: float) -> int:
    """Return the minimum number of 24h days needed to log `hours`."""
    if hours <= 0.0:
        return 0
    return min(7, max(1, math.ceil(float(hours) / 24.0)))


def max_weekly_off_days(period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS) -> int:
    """Return the maximum recurring weekly off days allowed for `period_target_hours`."""
    eff = max(float(MIN_PERIOD_TARGET_HOURS), float(period_target_hours or DEFAULT_PERIOD_TARGET_HOURS))
    req = max(1, min_working_days_for_hours(eff))
    return max(0, 7 - req)


def _clean_date_set(dates: Iterable[str]) -> Set[str]:
    out: Set[str] = set()
    for raw in dates:
        if isinstance(raw, str):
            text = raw.strip()
            if len(text) >= 10:
                out.add(text[:10])
    return out


def compute_period_goals_plan(
    local: Optional[LocalTrackerSnapshot],
    linked: Optional[LinkedAccountsState],
    today_net_sec: Optional[float] = None,
    fallback_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
    today_iso: Optional[str] = None,
    manual_daily_target_enabled: bool = False,
    manual_daily_target_minutes: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    off_weekdays: Iterable[int] = (),
    skipped_dates: Iterable[str] = (),
    unskipped_dates: Iterable[str] = (),
    date_daily_targets: Optional[Dict[str, int]] = None,
    manual_daily_targets: Optional[Dict[int, int]] = None,
    skip_off_days_in_period: bool = True,
) -> PeriodGoalsPlan:
    """Compute the full chronological 7-slot period plan, bonus days, surplus, and validation."""
    t_iso = today_iso or campus_today().isoformat()
    today_date = datetime.date.fromisoformat(t_iso)
    effective_target, attendo_min = resolve_effective_period_target(fallback_target_hours, linked)

    if today_net_sec is not None:
        today_net_val = max(0.0, float(today_net_sec))
    elif local is not None:
        today_net_val = compute_effective_today_metrics(local, linked)[0]
    else:
        today_net_val = 0.0

    bonus_days: Tuple[BonusDayEntry, ...] = ()
    past_entries: List[Tuple[str, float]] = []
    remaining_dates: List[datetime.date] = []
    today_counted = False

    if linked and linked.attendo_linked and linked.current_period is not None:
        cp = linked.current_period
        if cp.days:
            prior_days = sorted([d for d in cp.days if d.date[:10] < t_iso], key=lambda d: d.date)
            today_attendo_days = [d for d in cp.days if d.date[:10] == t_iso]
            today_counted = any(d.counted for d in today_attendo_days)
            achieved_today_hours = max(
                today_net_val / 3600.0,
                float(linked.attendo_recorded_today_seconds or 0.0) / 3600.0,
                sum(d.hours for d in today_attendo_days),
            )
            past_counted = [d for d in prior_days if d.counted][:7]
            bonus_days = tuple(
                BonusDayEntry(date=d.date[:10], hours=float(d.hours))
                for d in prior_days
                if not d.counted and d.hours > 0.0
            )
            achieved_prior_hours = sum(float(d.hours) for d in prior_days)
            past_entries = [(d.date[:10], float(d.hours)) for d in past_counted]
        else:
            achieved_today_hours = max(
                today_net_val / 3600.0,
                float(linked.attendo_recorded_today_seconds or 0.0) / 3600.0,
            )
            achieved_prior_hours = max(0.0, float(cp.total))
            p_start_tmp = _parse_iso_date_prefix(cp.start) or today_date
            prior_cnt = min(6, max(0, (today_date - p_start_tmp).days))
            per_prior = (achieved_prior_hours / prior_cnt) if prior_cnt > 0 else 0.0
            past_entries = [((p_start_tmp + datetime.timedelta(days=i)).isoformat(), per_prior) for i in range(prior_cnt)]

        rem_slot_count = max(0, 7 - len(past_entries))
        remaining_dates = [today_date + datetime.timedelta(days=i) for i in range(rem_slot_count)]
    else:
        achieved_prior_hours = (
            max(0.0, (float(local.period.net_seconds) - float(local.today.net_seconds)) / 3600.0)
            if local is not None
            else 0.0
        )
        achieved_today_hours = today_net_val / 3600.0
        p_start = _parse_iso_date_prefix(local.period_start) if local is not None else None
        if p_start is None:
            fallback_dt = campus_now(datetime.datetime.combine(today_date, datetime.time(12, 0)))
            p_start = attendo_period_bounds(fallback_dt)[0]
        cal_dates = [p_start + datetime.timedelta(days=i) for i in range(7)]
        if cal_dates[0] <= today_date <= cal_dates[-1]:
            past_dates = [d for d in cal_dates if d < today_date]
            per_prior = (achieved_prior_hours / len(past_dates)) if past_dates else 0.0
            past_entries = [(d.isoformat(), per_prior) for d in past_dates]
            remaining_dates = [d for d in cal_dates if d >= today_date]
        else:
            remaining_dates = [today_date + datetime.timedelta(days=i) for i in range(7)]

    off_wd_set = {w for w in off_weekdays if isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 6}
    skip_date_set = _clean_date_set(skipped_dates)
    unskip_date_set = _clean_date_set(unskipped_dates)

    can_toggle_off_map: Dict[datetime.date, bool] = {}
    is_off_map: Dict[datetime.date, bool] = {}
    for d in remaining_dates:
        can_off = not (d == today_date and today_counted)
        can_toggle_off_map[d] = can_off
        is_off_map[d] = False if not can_off else is_date_skipped(d, off_wd_set, skip_date_set, unskip_date_set)

    today_is_off = is_off_map.get(
        today_date,
        is_date_skipped(today_date, off_wd_set, skip_date_set, unskip_date_set) if not today_counted else False,
    )

    if skip_off_days_in_period:
        working_dates = [d for d in remaining_dates if not is_off_map[d]]
    else:
        working_dates = list(remaining_dates)

    override_h: Dict[datetime.date, float] = {}
    for d in working_dates:
        d_iso = d.isoformat()
        mins_val: Optional[int] = None
        if date_daily_targets and d_iso in date_daily_targets:
            raw_v = date_daily_targets[d_iso]
            if isinstance(raw_v, int) and not isinstance(raw_v, bool) and raw_v > 0:
                mins_val = raw_v
        elif manual_daily_targets and d.weekday() in manual_daily_targets:
            raw_v = manual_daily_targets[d.weekday()]
            if isinstance(raw_v, int) and not isinstance(raw_v, bool) and raw_v > 0:
                mins_val = raw_v
        if mins_val is not None:
            clamped_m = max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, mins_val))
            override_h[d] = clamped_m / 60.0

    rem_from_prior = max(0.0, effective_target - achieved_prior_hours)
    today_in_remaining = today_date in remaining_dates
    today_in_working = today_date in working_dates

    slot_targets: Dict[datetime.date, float] = {}
    if not manual_daily_target_enabled:
        pinned_hours_all = sum(override_h[d] for d in working_dates if d in override_h)
        unpinned_all = [d for d in working_dates if d not in override_h]
        today_auto_per_day = (max(0.0, rem_from_prior - pinned_hours_all) / len(unpinned_all)) if unpinned_all else 0.0

        if not today_in_working:
            today_target_hours = 0.0
        elif today_date in override_h:
            today_target_hours = override_h[today_date]
        elif rem_from_prior <= 0.0:
            today_target_hours = 0.0
        else:
            today_target_hours = today_auto_per_day

        if not today_in_remaining:
            today_effective = 0.0
            today_surplus = 0.0
        elif today_is_off:
            today_effective = achieved_today_hours
            today_surplus = achieved_today_hours
        else:
            today_effective = max(today_target_hours, achieved_today_hours)
            today_surplus = max(0.0, achieved_today_hours - today_target_hours)

        future_working = [d for d in working_dates if d > today_date]
        rem_for_future = max(0.0, effective_target - achieved_prior_hours - today_effective)
        future_pinned_hours = sum(override_h[d] for d in future_working if d in override_h)
        future_unpinned = [d for d in future_working if d not in override_h]
        future_auto_per_day = (
            max(0.0, rem_for_future - future_pinned_hours) / len(future_unpinned)
            if future_unpinned
            else 0.0
        )

        for d in remaining_dates:
            if d not in working_dates:
                slot_targets[d] = 0.0
            elif d == today_date:
                slot_targets[d] = today_target_hours
            elif d in override_h:
                slot_targets[d] = override_h[d]
            else:
                slot_targets[d] = future_auto_per_day

        auto_per_day_display = future_auto_per_day if future_unpinned else today_auto_per_day
        any_auto_over_24h = (
            (today_date in unpinned_all and today_auto_per_day > 24.0 + 1e-6)
            or (bool(future_unpinned) and future_auto_per_day > 24.0 + 1e-6)
        )
    else:
        clamped_fixed_min = max(
            MIN_MANUAL_DAILY_TARGET_MINUTES,
            min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(manual_daily_target_minutes)),
        )
        fixed_h = clamped_fixed_min / 60.0
        today_auto_per_day = fixed_h
        auto_per_day_display = fixed_h

        if not today_in_working:
            today_target_hours = 0.0
        else:
            today_target_hours = override_h.get(today_date, fixed_h)

        if not today_in_remaining:
            today_effective = 0.0
            today_surplus = 0.0
        elif today_is_off:
            today_effective = achieved_today_hours
            today_surplus = achieved_today_hours
        else:
            today_effective = max(today_target_hours, achieved_today_hours)
            today_surplus = max(0.0, achieved_today_hours - today_target_hours)

        for d in remaining_dates:
            if d not in working_dates:
                slot_targets[d] = 0.0
            else:
                slot_targets[d] = override_h.get(d, fixed_h)
        any_auto_over_24h = False

    slots: List[PeriodDaySlot] = []
    for idx, (d_str, hrs) in enumerate(past_entries):
        d_obj = datetime.date.fromisoformat(d_str)
        slots.append(
            PeriodDaySlot(
                slot_index=idx,
                date=d_str,
                weekday=d_obj.weekday(),
                status='past_done',
                counted=True,
                logged_hours=float(hrs),
                target_hours=float(hrs),
                is_off=False,
                is_custom=False,
                is_editable=False,
                can_toggle_off=False,
            )
        )

    for offset, d in enumerate(remaining_dates):
        idx = len(past_entries) + offset
        is_today = (d == today_date)
        is_off = is_off_map[d]
        logged_h = achieved_today_hours if is_today else 0.0
        slots.append(
            PeriodDaySlot(
                slot_index=idx,
                date=d.isoformat(),
                weekday=d.weekday(),
                status='today' if is_today else 'upcoming',
                counted=bool(is_today and today_counted),
                logged_hours=logged_h,
                target_hours=slot_targets.get(d, 0.0),
                is_off=is_off,
                is_custom=(d in override_h) and not is_off,
                is_editable=True,
                can_toggle_off=can_toggle_off_map[d],
            )
        )

    planned_future_hours = sum(s.target_hours for s in slots if s.status == 'upcoming' and not s.is_off)
    planned_total_hours = achieved_prior_hours + today_effective + planned_future_hours
    shortfall_raw = max(0.0, effective_target - planned_total_hours)
    shortfall_hours = 0.0 if shortfall_raw < 1e-3 else shortfall_raw

    achieved_total_hours = achieved_prior_hours + achieved_today_hours
    remaining_to_target = max(0.0, effective_target - achieved_total_hours)
    no_working = len(working_dates) == 0 and remaining_to_target > 1e-3
    exceeds_24h = any_auto_over_24h or no_working

    if no_working:
        invalid_reason = 'no_working_days'
        is_valid = False
    elif exceeds_24h:
        invalid_reason = 'exceeds_24h'
        is_valid = False
    elif shortfall_hours > 0.0:
        invalid_reason = 'shortfall'
        is_valid = False
    else:
        invalid_reason = ''
        is_valid = True

    bonus_total_hours = sum(b.hours for b in bonus_days)
    counted_days_so_far = len(past_entries) + (1 if today_counted else 0)

    return PeriodGoalsPlan(
        attendo_min_hours=attendo_min,
        target_hours=effective_target,
        achieved_prior_hours=achieved_prior_hours,
        achieved_today_hours=achieved_today_hours,
        achieved_total_hours=achieved_total_hours,
        bonus_days=bonus_days,
        bonus_total_hours=bonus_total_hours,
        counted_days_so_far=counted_days_so_far,
        remaining_to_target_hours=remaining_to_target,
        remaining_from_prior_hours=rem_from_prior,
        slots=tuple(slots),
        working_dates=tuple(working_dates),
        working_days=len(working_dates),
        today_is_off=today_is_off,
        today_target_hours=today_target_hours,
        today_surplus_hours=today_surplus,
        auto_per_day_hours=auto_per_day_display,
        today_auto_per_day_hours=today_auto_per_day,
        planned_total_hours=planned_total_hours,
        shortfall_hours=shortfall_hours,
        exceeds_24h=exceeds_24h,
        is_valid=is_valid,
        invalid_reason=invalid_reason,
    )


def compute_period_remaining_summary(
    local: Optional[LocalTrackerSnapshot],
    linked: Optional[LinkedAccountsState],
    fallback_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
    today_iso: Optional[str] = None,
    off_weekdays: Iterable[int] = (),
    skipped_dates: Iterable[str] = (),
    skip_off_days_in_period: bool = True,
    unskipped_dates: Iterable[str] = (),
) -> Tuple[int, float, bool]:
    """Return (working_days, remaining_period_hours, today_is_off) for open or closed periods."""
    plan = compute_period_goals_plan(
        local=local,
        linked=linked,
        today_net_sec=0.0,
        fallback_target_hours=fallback_target_hours,
        today_iso=today_iso,
        off_weekdays=off_weekdays,
        skipped_dates=skipped_dates,
        unskipped_dates=unskipped_dates,
        skip_off_days_in_period=skip_off_days_in_period,
    )
    return (plan.working_days, plan.remaining_from_prior_hours, plan.today_is_off)


def compute_auto_daily_plan(
    local: Optional[LocalTrackerSnapshot],
    linked: Optional[LinkedAccountsState],
    fallback_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
    today_iso: Optional[str] = None,
    off_weekdays: Iterable[int] = (),
    skipped_dates: Iterable[str] = (),
    skip_off_days_in_period: bool = True,
    manual_daily_targets: Optional[Dict[int, int]] = None,
    date_daily_targets: Optional[Dict[str, int]] = None,
    unskipped_dates: Iterable[str] = (),
    today_net_sec: Optional[float] = 0.0,
) -> AutoDailyPlan:
    """Compute remaining-period Auto targets, rebalancing unpinned working days around custom day overrides."""
    plan = compute_period_goals_plan(
        local=local,
        linked=linked,
        today_net_sec=today_net_sec,
        fallback_target_hours=fallback_target_hours,
        today_iso=today_iso,
        manual_daily_target_enabled=False,
        off_weekdays=off_weekdays,
        skipped_dates=skipped_dates,
        unskipped_dates=unskipped_dates,
        date_daily_targets=date_daily_targets,
        manual_daily_targets=manual_daily_targets,
        skip_off_days_in_period=skip_off_days_in_period,
    )
    pinned_slots = [s for s in plan.slots if s.status != 'past_done' and not s.is_off and s.is_custom]
    unpinned_slots = [s for s in plan.slots if s.status != 'past_done' and not s.is_off and not s.is_custom]
    pinned_remaining_hours = sum(s.target_hours for s in pinned_slots)
    unpinned_remaining_days = len(unpinned_slots)
    auto_remaining_hours = max(0.0, plan.remaining_from_prior_hours - pinned_remaining_hours)

    return AutoDailyPlan(
        remaining_period_hours=plan.remaining_from_prior_hours,
        target_hours=plan.target_hours,
        working_dates=plan.working_dates,
        working_days=plan.working_days,
        today_is_off=plan.today_is_off,
        pinned_weekdays=tuple(sorted({s.weekday for s in pinned_slots})),
        pinned_remaining_hours=pinned_remaining_hours,
        unpinned_remaining_days=unpinned_remaining_days,
        auto_remaining_hours=auto_remaining_hours,
        auto_per_day_hours=plan.today_auto_per_day_hours,
        exceeds_24h=plan.exceeds_24h,
    )


def can_add_off_day(
    local: Optional[LocalTrackerSnapshot],
    linked: Optional[LinkedAccountsState],
    fallback_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
    today_iso: Optional[str] = None,
    off_weekdays: Iterable[int] = (),
    skipped_dates: Iterable[str] = (),
    skip_off_days_in_period: bool = True,
    add_weekday: Optional[int] = None,
    add_skipped_date: Optional[str] = None,
    unskipped_dates: Iterable[str] = (),
    manual_daily_target_enabled: bool = False,
    manual_daily_target_minutes: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    date_daily_targets: Optional[Dict[str, int]] = None,
    manual_daily_targets: Optional[Dict[int, int]] = None,
    today_net_sec: Optional[float] = 0.0,
) -> Tuple[bool, str, int, float]:
    """Check whether adding a weekly off day or one-off skipped date keeps the target achievable (>= 30h & <= 24h/day).

    Returns (allowed, reason, min_required_days, hours_value).
    """
    cur_plan = compute_period_goals_plan(
        local=local,
        linked=linked,
        today_net_sec=today_net_sec,
        fallback_target_hours=fallback_target_hours,
        today_iso=today_iso,
        manual_daily_target_enabled=manual_daily_target_enabled,
        manual_daily_target_minutes=manual_daily_target_minutes,
        off_weekdays=off_weekdays,
        skipped_dates=skipped_dates,
        unskipped_dates=unskipped_dates,
        date_daily_targets=date_daily_targets,
        manual_daily_targets=manual_daily_targets,
        skip_off_days_in_period=True,
    )

    proposed_off = {w for w in off_weekdays if isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 6}
    proposed_skipped = [str(s).strip()[:10] for s in skipped_dates if isinstance(s, str) and len(s.strip()) >= 10]
    proposed_unskipped = [str(s).strip()[:10] for s in unskipped_dates if isinstance(s, str) and len(s.strip()) >= 10]

    if add_weekday is not None:
        proposed_off.add(add_weekday)
        max_off = max_weekly_off_days(cur_plan.target_hours)
        if len(proposed_off) > max_off:
            return (False, 'weekly_limit', 7 - max_off, cur_plan.target_hours)

    if add_skipped_date:
        iso = add_skipped_date.strip()[:10]
        if len(iso) == 10:
            if iso not in proposed_skipped:
                proposed_skipped.append(iso)
            proposed_unskipped = [d for d in proposed_unskipped if d != iso]

    prop_plan = compute_period_goals_plan(
        local=local,
        linked=linked,
        today_net_sec=today_net_sec,
        fallback_target_hours=fallback_target_hours,
        today_iso=today_iso,
        manual_daily_target_enabled=manual_daily_target_enabled,
        manual_daily_target_minutes=manual_daily_target_minutes,
        off_weekdays=proposed_off,
        skipped_dates=proposed_skipped,
        unskipped_dates=proposed_unskipped,
        date_daily_targets=date_daily_targets,
        manual_daily_targets=manual_daily_targets,
        skip_off_days_in_period=True,
    )
    if prop_plan.remaining_from_prior_hours > 0.0:
        min_rem_days = min_working_days_for_hours(prop_plan.remaining_from_prior_hours)
        if prop_plan.working_days < cur_plan.working_days and prop_plan.working_days < min_rem_days:
            return (False, 'period_limit', min_rem_days, prop_plan.remaining_from_prior_hours)

    if prop_plan.shortfall_hours > 0.0 and prop_plan.working_days < cur_plan.working_days:
        return (False, 'shortfall_limit', prop_plan.working_days, prop_plan.shortfall_hours)

    return (True, '', 0, 0.0)


def calculate_daily_average_target(
    local: LocalTrackerSnapshot,
    linked: Optional[LinkedAccountsState],
    today_net_sec: float,
    fallback_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
    today_iso: Optional[str] = None,
    manual_daily_target_enabled: bool = False,
    manual_daily_target_minutes: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    off_weekdays: Iterable[int] = (),
    skipped_dates: Iterable[str] = (),
    manual_daily_targets: Optional[Dict[int, int]] = None,
    skip_off_days_in_period: bool = True,
    date_daily_targets: Optional[Dict[str, int]] = None,
    unskipped_dates: Iterable[str] = (),
) -> DailyTargetProgress:
    """Compute today's daily target (manual/per-day or auto-rebalanced remaining hours / unpinned days)."""
    t_iso = today_iso or campus_today().isoformat()
    today_date = datetime.date.fromisoformat(t_iso)
    plan = compute_period_goals_plan(
        local=local,
        linked=linked,
        today_net_sec=today_net_sec,
        fallback_target_hours=fallback_target_hours,
        today_iso=t_iso,
        manual_daily_target_enabled=manual_daily_target_enabled,
        manual_daily_target_minutes=manual_daily_target_minutes,
        off_weekdays=off_weekdays,
        skipped_dates=skipped_dates,
        unskipped_dates=unskipped_dates,
        date_daily_targets=date_daily_targets,
        manual_daily_targets=manual_daily_targets,
        skip_off_days_in_period=skip_off_days_in_period,
    )
    remaining_days = plan.working_days
    remaining_period_hours = plan.remaining_from_prior_hours

    net_val = max(0.0, float(today_net_sec))
    if plan.today_is_off:
        return DailyTargetProgress(
            remaining_period_hours=remaining_period_hours,
            remaining_days=max(0, remaining_days),
            daily_target_seconds=0.0,
            today_net_seconds=net_val,
            remaining_today_seconds=0.0,
            fraction=1.0,
            done=True,
            is_manual_target=False,
            is_off_day=True,
        )

    today_slot = next((s for s in plan.slots if s.date == t_iso), None)
    is_custom_or_fixed = bool(manual_daily_target_enabled or (today_slot and today_slot.is_custom))
    daily_target_sec = max(0.0, plan.today_target_hours * 3600.0)
    if daily_target_sec <= 0.0:
        return DailyTargetProgress(
            remaining_period_hours=remaining_period_hours,
            remaining_days=max(1, remaining_days),
            daily_target_seconds=0.0,
            today_net_seconds=net_val,
            remaining_today_seconds=0.0,
            fraction=1.0,
            done=True,
            is_manual_target=is_custom_or_fixed,
            is_off_day=False,
        )

    rem_today = max(0.0, daily_target_sec - net_val)
    done = rem_today <= 0.0
    frac = 1.0 if done else max(0.0, min(1.0, net_val / daily_target_sec))
    return DailyTargetProgress(
        remaining_period_hours=remaining_period_hours,
        remaining_days=max(1, remaining_days),
        daily_target_seconds=daily_target_sec,
        today_net_seconds=net_val,
        remaining_today_seconds=rem_today,
        fraction=frac,
        done=done,
        is_manual_target=is_custom_or_fixed,
        is_off_day=False,
    )


def compute_current_period_day(
    local: LocalTrackerSnapshot,
    linked: Optional[LinkedAccountsState],
    today_iso: Optional[str] = None,
) -> Tuple[int, int, bool]:
    """Return (current_day_1based, total_days=7, today_counted) for the active period."""
    t_iso = today_iso or campus_today().isoformat()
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
            else attendo_period_bounds(campus_now(datetime.datetime.combine(today_date, datetime.time(12, 0))))[0]
        )
    except ValueError:
        p_start = attendo_period_bounds(campus_now(datetime.datetime.combine(today_date, datetime.time(12, 0))))[0]
    current_day = max(1, min(total_days, (today_date - p_start).days + 1))
    return (current_day, total_days, False)


def format_eta_clock(now_ts: float, remaining_seconds: float) -> str:
    """Return local campus HH:MM clock time when remaining_seconds will be reached."""
    target_dt = campus_now(datetime.datetime.fromtimestamp(now_ts, campus_zone())) + datetime.timedelta(
        seconds=max(0.0, float(remaining_seconds))
    )
    return target_dt.strftime('%H:%M')


def build_day_active_segments(
    local: LocalTrackerSnapshot,
    now_ts: Optional[float] = None,
) -> Tuple[float, float, List[Tuple[float, float]], float]:
    """Build today's unlocked active intervals [(start_ts, end_ts), ...] and timeline window."""
    ts = float(now_ts if now_ts is not None else local.now_ts)
    zone = campus_zone()
    now_dt = campus_now(datetime.datetime.fromtimestamp(ts, zone))
    day_start_dt = now_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    day_start = day_start_dt.timestamp()
    day_end = (day_start_dt + datetime.timedelta(days=1)).timestamp()

    # Default 08:00 -> 20:00 window; expand in 2h steps if sessions or now fall outside
    start_hour = 8
    end_hour = 20
    if now_dt.hour >= 20:
        end_hour = min(24, ((now_dt.hour // 2) + 1) * 2)

    active_segments: List[Tuple[float, float]] = []
    for sess in local.recent_sessions:
        s_end = ts if sess.live else min(float(sess.end_ts), ts)
        lo = max(float(sess.start_ts), day_start)
        hi = min(s_end, ts, day_end)
        if hi <= lo:
            continue

        s_dt = campus_now(datetime.datetime.fromtimestamp(lo, zone))
        if s_dt.hour < start_hour:
            start_hour = max(0, (s_dt.hour // 2) * 2)

        locks = clip_and_merge_intervals(
            [(float(iv[0]), (float(iv[1]) if iv[1] is not None else None)) for iv in sess.intervals],
            lo,
            hi,
        )
        cursor = lo
        for lk_a, lk_b in locks:
            if lk_a > cursor:
                active_segments.append((cursor, lk_a))
            cursor = max(cursor, lk_b)
        if hi > cursor:
            active_segments.append((cursor, hi))

    win_start = (day_start_dt + datetime.timedelta(hours=start_hour)).timestamp()
    win_end = (day_start_dt + datetime.timedelta(hours=end_hour)).timestamp()
    clipped_segs = [
        (max(a, win_start), min(b, win_end))
        for a, b in sorted(active_segments)
        if min(b, win_end) > max(a, win_start)
    ]
    return (win_start, win_end, clipped_segs, ts)


def build_simulated_local_and_linked(
    mode: str,
    now_ts: Optional[float] = None,
) -> Tuple[LocalTrackerSnapshot, LinkedAccountsState]:
    """Build deterministic simulated snapshots for --simulate active|locked|done|unlinked."""
    ts = now_ts if now_ts is not None else datetime.datetime.now().timestamp()
    cur_dt = campus_now(datetime.datetime.fromtimestamp(ts, campus_zone()))
    today = cur_dt.date()
    today_iso = today.isoformat()
    p_start, p_end = attendo_period_bounds(cur_dt)

    if mode == 'done':
        n_prior = 4
        prior_hours = 24.0
        today_net = 6 * 3600 + 42 * 60 + 18
        today_locked = 24 * 60 + 10
        period_net = 30 * 3600 + 24 * 60
        week_net = 30 * 3600 + 24 * 60
        month_net = 72 * 3600 + 15 * 60
        locked_now = False
    else:
        n_prior = 3
        prior_hours = 18.0
        # 2h 06m 11s (2.10h) -> 70% of 3.00h daily average target (12h left / 4 days)
        today_net = 2 * 3600 + 6 * 60 + 11
        today_locked = 32 * 60 + 15
        period_net = 20 * 3600 + 6 * 60 + 11 if mode != 'unlinked' else today_net
        week_net = 24 * 3600 + 10 * 60 if mode != 'unlinked' else today_net
        month_net = 68 * 3600 + 24 * 60 if mode != 'unlinked' else today_net
        locked_now = (mode == 'locked')

    if today != p_start + datetime.timedelta(days=n_prior):
        p_start = today - datetime.timedelta(days=n_prior)
        p_end = p_start + datetime.timedelta(days=6)

    today_gross = today_net + today_locked
    sess_start = ts - today_gross
    cur_sess = SessionRecord(
        host='c3r3p4.1337.ma',
        session_id='c21',
        start_ts=sess_start,
        end_ts=ts,
        live=True,
        locked_now=locked_now,
        gross_sec=today_gross,
        locked_sec=today_locked,
        net_sec=today_net,
        lock_count=3,
        intervals=[[sess_start + 1200, sess_start + 1200 + today_locked]],
    )
    locks = [
        LockPeriod(
            start=(cur_dt - datetime.timedelta(hours=1, minutes=45)).isoformat(),
            end=(cur_dt - datetime.timedelta(hours=1, minutes=30)).isoformat(),
            seconds=15 * 60,
            ongoing=False,
        ),
        LockPeriod(
            start=(cur_dt - datetime.timedelta(minutes=45)).isoformat(),
            end=(cur_dt - datetime.timedelta(minutes=27, seconds=45)).isoformat(),
            seconds=17 * 60 + 15,
            ongoing=locked_now,
        ),
    ]

    local = LocalTrackerSnapshot(
        now_ts=ts,
        current_session=cur_sess,
        today=WindowTotals(today_net, today_locked, today_gross, 1),
        period_start=p_start.isoformat(),
        period_end=p_end.isoformat(),
        period=WindowTotals(today_net, today_locked, today_gross, 1),
        week=WindowTotals(today_net, today_locked, today_gross, 1),
        month=WindowTotals(today_net, today_locked, today_gross, 1),
        today_locks=locks,
        recent_sessions=[cur_sess],
    )

    if mode == 'unlinked':
        linked = LinkedAccountsState(
            attendo_linked=False,
            attendo_error='Sign in to 1337 Attendo',
            intra_linked=False,
            intra_error='Sign in to 42 Intra',
            fetched_at=ts,
        )
        return (local, linked)

    if mode == 'done':
        prior_hours = 24.0
        cur_days = [
            AttendanceDay(date=(p_start + datetime.timedelta(days=0)).isoformat(), hours=6.0, counted=True),
            AttendanceDay(date=(p_start + datetime.timedelta(days=1)).isoformat(), hours=6.0, counted=True),
            AttendanceDay(date=(p_start + datetime.timedelta(days=2)).isoformat(), hours=6.0, counted=True),
            AttendanceDay(date=(p_start + datetime.timedelta(days=3)).isoformat(), hours=6.0, counted=True),
        ]
    else:
        prior_hours = 18.0
        cur_days = [
            AttendanceDay(date=(p_start + datetime.timedelta(days=0)).isoformat(), hours=6.0, counted=True),
            AttendanceDay(date=(p_start + datetime.timedelta(days=1)).isoformat(), hours=6.0, counted=True),
            AttendanceDay(date=(p_start + datetime.timedelta(days=2)).isoformat(), hours=6.0, counted=True),
        ]

    cur_period = AttendancePeriod(
        label='Current period',
        start=p_start.isoformat(),
        end=p_end.isoformat(),
        total=prior_hours,
        days=cur_days,
    )
    prev_period = AttendancePeriod(
        label='Previous period',
        start=(p_start - datetime.timedelta(days=7)).isoformat(),
        end=(p_start - datetime.timedelta(days=1)).isoformat(),
        total=32.0,
        days=[
            AttendanceDay(date=(p_start - datetime.timedelta(days=7 - i)).isoformat(), hours=5.0, counted=True)
            for i in range(7)
        ],
    )

    linked = LinkedAccountsState(
        attendo_linked=True,
        intra_linked=True,
        login='ael-biss',
        target_hours=30.0,
        current_period=cur_period,
        previous_period=prev_period,
        attendo_live_seconds=today_net,
        attendo_recorded_today_seconds=None,
        intra_today_seconds=today_gross,
        intra_yesterday_seconds=6 * 3600,
        intra_period_seconds=period_net,
        intra_week_seconds=week_net,
        intra_month_seconds=month_net,
        intra_daily={today_iso: today_gross},
        fetched_at=ts,
    )
    return (local, linked)
