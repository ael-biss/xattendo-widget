"""Pure calculation helpers for Xattendo logtime, Attendo period fusion, and simulation."""

import datetime
import math
from typing import Dict, Iterable, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from xattendo_widget.core.period import (
    _parse_iso_date_prefix,
    attendo_period_bounds,
    calculate_expected_recorded_hours,
    calculate_goal_progress,
    clip_and_merge_intervals,
    compute_current_period_day,
    compute_effective_today_metrics,
    merge_period_progress,
    resolve_effective_period_target,
    resolve_period_bounds,
)
from xattendo_widget.core.simulation import build_simulated_local_and_linked
from xattendo_widget.core.timeline import build_day_active_segments
from xattendo_widget.core.formatting import (
    campus_now,
    campus_today,
    campus_zone,
    format_compact_hours,
    format_dec_hours,
    format_eta_clock,
    format_hm,
    format_hms,
)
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



