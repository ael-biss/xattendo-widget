"""Data models for configuration, local session tracking, and linked 42 Intra / Attendo accounts."""

from xattendo_widget.models.attendance import (
    AttendanceDay,
    AttendanceGoal,
    AttendancePeriod,
    AttendoBarSlot,
    AutoDailyPlan,
    BonusDayEntry,
    DailyTargetProgress,
    GoalProgress,
    LockPeriod,
    PeriodDaySlot,
    PeriodGoalsPlan,
)
from xattendo_widget.models.colors import normalize_hex_color, parse_hex_color
from xattendo_widget.models.config import (
    VALID_BROWSERS,
    VALID_PILL_MODES,
    UserConfig,
    _max_weekly_off_days_for_target,
)
from xattendo_widget.models.session import (
    LinkedAccountsState,
    LocalTrackerSnapshot,
    SessionRecord,
    WindowTotals,
)

__all__ = [
    "VALID_BROWSERS",
    "VALID_PILL_MODES",
    "normalize_hex_color",
    "parse_hex_color",
    "_max_weekly_off_days_for_target",
    "UserConfig",
    "LockPeriod",
    "AttendanceDay",
    "AttendancePeriod",
    "AttendanceGoal",
    "AttendoBarSlot",
    "GoalProgress",
    "DailyTargetProgress",
    "AutoDailyPlan",
    "BonusDayEntry",
    "PeriodDaySlot",
    "PeriodGoalsPlan",
    "SessionRecord",
    "WindowTotals",
    "LocalTrackerSnapshot",
    "LinkedAccountsState",
]
