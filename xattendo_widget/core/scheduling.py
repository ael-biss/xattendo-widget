"""Off-day skip rules, capacity validation, and daily target scheduling."""

import datetime
import math
from typing import Dict, Iterable, Optional, Set, Tuple

from xattendo_widget.constants import (
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_PERIOD_TARGET_HOURS,
    MAX_MANUAL_DAILY_TARGET_MINUTES,
    MIN_MANUAL_DAILY_TARGET_MINUTES,
    MIN_PERIOD_TARGET_HOURS,
)
from xattendo_widget.core import formatting
from xattendo_widget.core.period import (
    _parse_iso_date_prefix,
    compute_effective_today_metrics,
    merge_period_progress,
    resolve_effective_period_target,
    resolve_period_bounds,
)
from xattendo_widget.models import (
    AutoDailyPlan,
    DailyTargetProgress,
    LinkedAccountsState,
    LocalTrackerSnapshot,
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
    off_wd = {
        w
        for w in off_weekdays
        if isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 6
    }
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


def max_weekly_off_days(
    period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS,
) -> int:
    """Return the maximum recurring weekly off days allowed for `period_target_hours`."""
    eff = max(
        float(MIN_PERIOD_TARGET_HOURS),
        float(period_target_hours or DEFAULT_PERIOD_TARGET_HOURS),
    )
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
    from xattendo_widget.core.goals_planner import compute_period_goals_plan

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
    from xattendo_widget.core.goals_planner import compute_period_goals_plan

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
    pinned_slots = [
        s
        for s in plan.slots
        if s.status != "past_done" and not s.is_off and s.is_custom
    ]
    unpinned_slots = [
        s
        for s in plan.slots
        if s.status != "past_done" and not s.is_off and not s.is_custom
    ]
    pinned_remaining_hours = sum(s.target_hours for s in pinned_slots)
    unpinned_remaining_days = len(unpinned_slots)
    auto_remaining_hours = max(
        0.0, plan.remaining_from_prior_hours - pinned_remaining_hours
    )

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
    from xattendo_widget.core.goals_planner import compute_period_goals_plan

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

    proposed_off = {
        w
        for w in off_weekdays
        if isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 6
    }
    proposed_skipped = [
        str(s).strip()[:10]
        for s in skipped_dates
        if isinstance(s, str) and len(s.strip()) >= 10
    ]
    proposed_unskipped = [
        str(s).strip()[:10]
        for s in unskipped_dates
        if isinstance(s, str) and len(s.strip()) >= 10
    ]

    if add_weekday is not None:
        proposed_off.add(add_weekday)
        max_off = max_weekly_off_days(cur_plan.target_hours)
        if len(proposed_off) > max_off:
            return (False, "weekly_limit", 7 - max_off, cur_plan.target_hours)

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
        if (
            prop_plan.working_days < cur_plan.working_days
            and prop_plan.working_days < min_rem_days
        ):
            return (
                False,
                "period_limit",
                min_rem_days,
                prop_plan.remaining_from_prior_hours,
            )

    if (
        prop_plan.shortfall_hours > 0.0
        and prop_plan.working_days < cur_plan.working_days
    ):
        return (
            False,
            "shortfall_limit",
            prop_plan.working_days,
            prop_plan.shortfall_hours,
        )

    return (True, "", 0, 0.0)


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
    t_iso = today_iso or formatting.campus_today().isoformat()
    today_date = datetime.date.fromisoformat(t_iso)
    from xattendo_widget.core.goals_planner import compute_period_goals_plan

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
    is_custom_or_fixed = bool(
        manual_daily_target_enabled or (today_slot and today_slot.is_custom)
    )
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
