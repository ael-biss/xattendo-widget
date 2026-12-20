"""Local session tracking and linked 42 Intra / Attendo state models."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from xattendo_widget.models.attendance import AttendancePeriod, LockPeriod


@dataclass(frozen=True)
class SessionRecord:
    host: str
    session_id: str
    start_ts: float
    end_ts: float
    live: bool
    locked_now: bool
    gross_sec: float
    locked_sec: float
    net_sec: float
    lock_count: int
    intervals: List[List[Optional[float]]] = field(default_factory=list)


@dataclass(frozen=True)
class WindowTotals:
    net_seconds: float
    locked_seconds: float
    gross_seconds: float
    sessions: int


@dataclass
class LocalTrackerSnapshot:
    now_ts: float
    current_session: Optional[SessionRecord]
    today: WindowTotals
    period_start: str
    period_end: str
    period: WindowTotals
    week: WindowTotals
    month: WindowTotals
    today_locks: List[LockPeriod] = field(default_factory=list)
    recent_sessions: List[SessionRecord] = field(default_factory=list)
    calibration_pending: bool = False
    calibration_ready_to_snapshot: bool = False
    calibration_dismissed: bool = False
    today_calibrated: bool = False
    today_baseline_seconds: float = 0.0


@dataclass
class LinkedAccountsState:
    attendo_linked: bool = False
    attendo_error: Optional[str] = None
    intra_linked: bool = False
    intra_error: Optional[str] = None
    login: Optional[str] = None
    target_hours: Optional[float] = None
    current_period: Optional[AttendancePeriod] = None
    previous_period: Optional[AttendancePeriod] = None
    attendo_live_seconds: Optional[float] = None
    attendo_recorded_today_seconds: Optional[float] = None
    intra_today_seconds: Optional[float] = None
    intra_yesterday_seconds: Optional[float] = None
    intra_period_seconds: Optional[float] = None
    intra_week_seconds: Optional[float] = None
    intra_month_seconds: Optional[float] = None
    intra_daily: Dict[str, float] = field(default_factory=dict)
    fetched_at: float = 0.0
