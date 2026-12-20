"""Attendance, period goal, and daily planning domain models."""

from dataclasses import dataclass, field
import datetime
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class LockPeriod:
    start: str
    end: str
    seconds: float
    ongoing: bool = False


@dataclass(frozen=True)
class AttendanceDay:
    date: str
    hours: float
    counted: bool


@dataclass(frozen=True)
class AttendancePeriod:
    label: str
    start: str
    end: str
    total: float
    days: List[AttendanceDay] = field(default_factory=list)

    @property
    def counted_days(self) -> int:
        return sum(1 for d in self.days if d.counted)


@dataclass(frozen=True)
class AttendanceGoal:
    target_seconds: float
    remaining_seconds: float
    remaining_days: int
    daily_seconds: Optional[float]


@dataclass(frozen=True)
class GoalProgress:
    target_seconds: Optional[float]
    required_seconds: Optional[float]
    remaining_seconds: Optional[float]
    minutes_left: Optional[int]
    percent: Optional[int]
    reached: bool


@dataclass(frozen=True)
class DailyTargetProgress:
    remaining_period_hours: float
    remaining_days: int
    daily_target_seconds: float
    today_net_seconds: float
    remaining_today_seconds: float
    fraction: float
    done: bool
    is_manual_target: bool = False
    is_off_day: bool = False


@dataclass(frozen=True)
class AutoDailyPlan:
    remaining_period_hours: float
    target_hours: float
    working_dates: Tuple[datetime.date, ...]
    working_days: int
    today_is_off: bool
    pinned_weekdays: Tuple[int, ...]
    pinned_remaining_hours: float
    unpinned_remaining_days: int
    auto_remaining_hours: float
    auto_per_day_hours: float
    exceeds_24h: bool


@dataclass(frozen=True)
class BonusDayEntry:
    date: str
    hours: float


@dataclass(frozen=True)
class AttendoBarSlot:
    slot_index: int
    date: str
    weekday: Optional[int]
    hours: Optional[float]
    counted: bool
    is_today: bool
    is_future: bool
    is_off: bool


@dataclass(frozen=True)
class PeriodDaySlot:
    slot_index: int
    date: str
    weekday: int
    status: str  # 'past_done' | 'today' | 'upcoming'
    counted: bool
    logged_hours: float
    target_hours: float
    is_off: bool
    is_custom: bool
    is_editable: bool
    can_toggle_off: bool


@dataclass(frozen=True)
class PeriodGoalsPlan:
    attendo_min_hours: float
    target_hours: float
    achieved_prior_hours: float
    achieved_today_hours: float
    achieved_total_hours: float
    bonus_days: Tuple[BonusDayEntry, ...]
    bonus_total_hours: float
    counted_days_so_far: int
    remaining_to_target_hours: float
    remaining_from_prior_hours: float
    slots: Tuple[PeriodDaySlot, ...]
    working_dates: Tuple[datetime.date, ...]
    working_days: int
    today_is_off: bool
    today_target_hours: float
    today_surplus_hours: float
    auto_per_day_hours: float
    today_auto_per_day_hours: float
    planned_total_hours: float
    shortfall_hours: float
    exceeds_24h: bool
    is_valid: bool
    invalid_reason: str
