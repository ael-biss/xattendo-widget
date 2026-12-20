"""Facade re-exporting core calculation helpers for Xattendo logtime, Attendo period fusion, and simulation."""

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
from xattendo_widget.core.goals_planner import compute_period_goals_plan
from xattendo_widget.core.period import (
    _parse_iso_date_prefix,
    attendo_period_bounds,
    build_attendo_day_slots,
    calculate_expected_recorded_hours,
    calculate_goal_progress,
    clip_and_merge_intervals,
    compute_current_period_day,
    compute_effective_today_metrics,
    merge_period_progress,
    resolve_effective_period_target,
    resolve_period_bounds,
)
from xattendo_widget.core.scheduling import (
    _clean_date_set,
    calculate_daily_average_target,
    can_add_off_day,
    compute_auto_daily_plan,
    compute_period_remaining_summary,
    compute_period_skipped_indices,
    is_date_skipped,
    max_weekly_off_days,
    min_working_days_for_hours,
)
from xattendo_widget.core.simulation import build_simulated_local_and_linked
from xattendo_widget.core.timeline import build_day_active_segments

__all__ = [
    "campus_zone",
    "campus_now",
    "campus_today",
    "format_hm",
    "format_hms",
    "format_dec_hours",
    "format_compact_hours",
    "format_eta_clock",
    "attendo_period_bounds",
    "_parse_iso_date_prefix",
    "build_attendo_day_slots",
    "resolve_period_bounds",
    "calculate_goal_progress",
    "calculate_expected_recorded_hours",
    "clip_and_merge_intervals",
    "resolve_effective_period_target",
    "merge_period_progress",
    "compute_effective_today_metrics",
    "compute_current_period_day",
    "build_day_active_segments",
    "build_simulated_local_and_linked",
    "is_date_skipped",
    "compute_period_skipped_indices",
    "min_working_days_for_hours",
    "max_weekly_off_days",
    "_clean_date_set",
    "compute_period_remaining_summary",
    "compute_auto_daily_plan",
    "can_add_off_day",
    "calculate_daily_average_target",
    "compute_period_goals_plan",
]
