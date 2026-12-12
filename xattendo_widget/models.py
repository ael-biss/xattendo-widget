"""Data models for configuration, local session tracking, and linked 42 Intra / Attendo accounts."""

from dataclasses import dataclass, field
import datetime
import math
import re
from typing import Dict, List, Optional, Tuple

from xattendo_widget.constants import (
    DEFAULT_ALMOST_GOAL_MINUTES,
    DEFAULT_IDLE_FLASH_SECONDS,
    DEFAULT_IDLE_OVERLAY_COLOR,
    DEFAULT_IDLE_OVERLAY_OPACITY,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_PERIOD_TARGET_HOURS,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_SOUND_ENABLED,
    DEFAULT_SOUND_PRESET,
    DEFAULT_SOUND_VOLUME,
    MAX_IDLE_FLASH_SECONDS,
    MAX_IDLE_OVERLAY_OPACITY,
    MAX_IDLE_OVERLAY_SIZE_PCT,
    MAX_MANUAL_DAILY_TARGET_MINUTES,
    MAX_PERIOD_TARGET_HOURS,
    MAX_SOUND_VOLUME,
    MIN_IDLE_FLASH_SECONDS,
    MIN_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_SIZE_PCT,
    MIN_MANUAL_DAILY_TARGET_MINUTES,
    MIN_PERIOD_TARGET_HOURS,
    MIN_SOUND_VOLUME,
    VALID_SOUND_PRESETS,
)
from xattendo_widget.i18n import normalize_lang

VALID_PILL_MODES = ('hms', 'hours', 'period_pct')
VALID_BROWSERS = ('auto', 'brave', 'firefox', 'chrome', 'none')
_HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')


def normalize_hex_color(raw: object, default: str = DEFAULT_IDLE_OVERLAY_COLOR) -> str:
    """Validate #rrggbb hex color string and return lowercase normalized value."""
    if isinstance(raw, str):
        text = raw.strip()
        if _HEX_COLOR_RE.match(text):
            return text.lower()
    return default


def parse_hex_color(hex_color: str) -> Tuple[float, float, float]:
    """Convert a #rrggbb hex string into normalized (r, g, b) floats in [0.0, 1.0]."""
    clean = normalize_hex_color(hex_color, DEFAULT_IDLE_OVERLAY_COLOR)
    r = int(clean[1:3], 16) / 255.0
    g = int(clean[3:5], 16) / 255.0
    b = int(clean[5:7], 16) / 255.0
    return (r, g, b)


def _max_weekly_off_days_for_target(target_hours: float) -> int:
    eff = max(MIN_PERIOD_TARGET_HOURS, float(target_hours or DEFAULT_PERIOD_TARGET_HOURS))
    req = min(7, max(1, math.ceil(eff / 24.0)))
    return max(0, 7 - req)


@dataclass
class UserConfig:
    refresh_interval_seconds: int = DEFAULT_REFRESH_INTERVAL
    pill_display_mode: str = 'hms'     # 'hms' | 'hours' | 'period_pct'
    browser_preference: str = 'auto'   # 'auto' | 'brave' | 'firefox' | 'chrome' | 'none'
    period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS
    intra_login: str = ''
    attendo_token: str = ''
    intra_cookie: str = ''
    notifications_enabled: bool = True
    goal_reached_notify: bool = True
    almost_goal_enabled: bool = True
    almost_goal_minutes: int = DEFAULT_ALMOST_GOAL_MINUTES
    widget_x: Optional[int] = None
    widget_y: Optional[int] = None
    top_bar_mode: bool = True
    top_bar_x: Optional[int] = None
    position_locked: bool = False
    show_pill_eta: bool = True
    idle_flash_enabled: bool = False
    idle_flash_seconds: int = DEFAULT_IDLE_FLASH_SECONDS
    idle_overlay_enabled: bool = True
    idle_overlay_color: str = DEFAULT_IDLE_OVERLAY_COLOR
    idle_overlay_opacity: float = DEFAULT_IDLE_OVERLAY_OPACITY
    idle_overlay_size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT
    idle_overlay_pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X
    idle_overlay_pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y
    manual_daily_target_enabled: bool = False
    manual_daily_target_minutes: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES
    manual_daily_targets: Dict[int, int] = field(default_factory=dict)
    date_daily_targets: Dict[str, int] = field(default_factory=dict)
    off_weekdays: List[int] = field(default_factory=list)
    skipped_dates: List[str] = field(default_factory=list)
    unskipped_dates: List[str] = field(default_factory=list)
    skip_off_days_in_period: bool = True
    silence_idle_on_off_days: bool = True
    sound_enabled: bool = DEFAULT_SOUND_ENABLED
    sound_volume: int = DEFAULT_SOUND_VOLUME
    sound_preset: str = DEFAULT_SOUND_PRESET
    onboarding_completed: bool = False
    language: str = 'en'
    period_start_weekday: Optional[int] = None
    cached_period_start: str = ''
    cached_period_end: str = ''

    def to_dict(self) -> dict:
        return {
            'refreshIntervalSeconds': self.refresh_interval_seconds,
            'pillDisplayMode': self.pill_display_mode,
            'browserPreference': self.browser_preference,
            'periodTargetHours': max(MIN_PERIOD_TARGET_HOURS, min(MAX_PERIOD_TARGET_HOURS, float(self.period_target_hours or DEFAULT_PERIOD_TARGET_HOURS))),
            'intraLogin': self.intra_login,
            'attendoToken': self.attendo_token,
            'intraCookie': self.intra_cookie,
            'notificationsEnabled': self.notifications_enabled,
            'goalReachedNotify': self.goal_reached_notify,
            'almostGoalEnabled': self.almost_goal_enabled,
            'almostGoalMinutes': self.almost_goal_minutes,
            'widgetX': self.widget_x,
            'widgetY': self.widget_y,
            'topBarMode': self.top_bar_mode,
            'topBarX': self.top_bar_x,
            'positionLocked': self.position_locked,
            'showPillEta': self.show_pill_eta,
            'idleFlashEnabled': self.idle_flash_enabled,
            'idleFlashSeconds': self.idle_flash_seconds,
            'idleOverlayEnabled': self.idle_overlay_enabled,
            'idleOverlayColor': normalize_hex_color(self.idle_overlay_color),
            'idleOverlayOpacity': round(float(self.idle_overlay_opacity), 2),
            'idleOverlaySizePct': int(self.idle_overlay_size_pct),
            'idleOverlayPosX': round(max(0.0, min(1.0, float(self.idle_overlay_pos_x))), 2),
            'idleOverlayPosY': round(max(0.0, min(1.0, float(self.idle_overlay_pos_y))), 2),
            'manualDailyTargetEnabled': self.manual_daily_target_enabled,
            'manualDailyTargetMinutes': int(self.manual_daily_target_minutes),
            'manualDailyTargets': {
                str(int(k)): max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(v)))
                for k, v in sorted(self.manual_daily_targets.items())
                if isinstance(k, int) and not isinstance(k, bool) and 0 <= k <= 6 and isinstance(v, int) and not isinstance(v, bool)
            },
            'dateDailyTargets': {
                str(k)[:10]: max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(v)))
                for k, v in sorted(self.date_daily_targets.items())
                if isinstance(k, str) and len(k.strip()) >= 10 and isinstance(v, int) and not isinstance(v, bool)
            },
            'offWeekdays': sorted({int(d) for d in self.off_weekdays if isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6})[:_max_weekly_off_days_for_target(self.period_target_hours)],
            'skippedDates': sorted({str(d)[:10] for d in self.skipped_dates if isinstance(d, str) and len(d.strip()) >= 10}),
            'unskippedDates': sorted({str(d)[:10] for d in self.unskipped_dates if isinstance(d, str) and len(d.strip()) >= 10}),
            'skipOffDaysInPeriod': self.skip_off_days_in_period,
            'silenceIdleOnOffDays': self.silence_idle_on_off_days,
            'soundEnabled': self.sound_enabled,
            'soundVolume': int(self.sound_volume),
            'soundPreset': self.sound_preset if self.sound_preset in VALID_SOUND_PRESETS else DEFAULT_SOUND_PRESET,
            'onboardingCompleted': self.onboarding_completed,
            'language': normalize_lang(self.language),
            'periodStartWeekday': self.period_start_weekday,
            'cachedPeriodStart': self.cached_period_start,
            'cachedPeriodEnd': self.cached_period_end,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'UserConfig':
        try:
            refresh_sec = int(data.get('refreshIntervalSeconds', DEFAULT_REFRESH_INTERVAL))
        except (TypeError, ValueError):
            refresh_sec = DEFAULT_REFRESH_INTERVAL
        refresh_sec = max(30, min(600, refresh_sec))

        try:
            almost_min = int(data.get('almostGoalMinutes', DEFAULT_ALMOST_GOAL_MINUTES))
        except (TypeError, ValueError):
            almost_min = DEFAULT_ALMOST_GOAL_MINUTES
        almost_min = max(5, min(120, almost_min))

        try:
            target_h = float(data.get('periodTargetHours', DEFAULT_PERIOD_TARGET_HOURS))
        except (TypeError, ValueError):
            target_h = DEFAULT_PERIOD_TARGET_HOURS
        target_h = max(MIN_PERIOD_TARGET_HOURS, min(MAX_PERIOD_TARGET_HOURS, target_h))

        mode = str(data.get('pillDisplayMode', 'hms') or 'hms').strip().lower()
        if mode not in VALID_PILL_MODES:
            mode = 'hms'

        browser = str(data.get('browserPreference', 'auto') or 'auto').strip().lower()
        if browser not in VALID_BROWSERS:
            browser = 'auto'

        wx = data.get('widgetX')
        wy = data.get('widgetY')
        tbx = data.get('topBarX')

        raw_wd = data.get('periodStartWeekday')
        period_wd: Optional[int] = (
            raw_wd
            if isinstance(raw_wd, int) and not isinstance(raw_wd, bool) and 0 <= raw_wd <= 6
            else None
        )

        def _clean_iso_date(raw: object) -> str:
            if not isinstance(raw, str):
                return ''
            text = raw.strip()
            if len(text) < 10:
                return ''
            try:
                return datetime.date.fromisoformat(text[:10]).isoformat()
            except ValueError:
                return ''

        try:
            raw_idle_sec = data.get('idleFlashSeconds', DEFAULT_IDLE_FLASH_SECONDS)
            idle_sec = int(raw_idle_sec) if not isinstance(raw_idle_sec, bool) else DEFAULT_IDLE_FLASH_SECONDS
        except (TypeError, ValueError):
            idle_sec = DEFAULT_IDLE_FLASH_SECONDS
        idle_sec = max(MIN_IDLE_FLASH_SECONDS, min(MAX_IDLE_FLASH_SECONDS, idle_sec))

        try:
            raw_opacity = data.get('idleOverlayOpacity', DEFAULT_IDLE_OVERLAY_OPACITY)
            overlay_opacity = float(raw_opacity) if not isinstance(raw_opacity, bool) else DEFAULT_IDLE_OVERLAY_OPACITY
        except (TypeError, ValueError):
            overlay_opacity = DEFAULT_IDLE_OVERLAY_OPACITY
        overlay_opacity = round(max(MIN_IDLE_OVERLAY_OPACITY, min(MAX_IDLE_OVERLAY_OPACITY, overlay_opacity)), 2)

        try:
            raw_size = data.get('idleOverlaySizePct', DEFAULT_IDLE_OVERLAY_SIZE_PCT)
            overlay_size = int(raw_size) if not isinstance(raw_size, bool) else DEFAULT_IDLE_OVERLAY_SIZE_PCT
        except (TypeError, ValueError):
            overlay_size = DEFAULT_IDLE_OVERLAY_SIZE_PCT
        overlay_size = max(MIN_IDLE_OVERLAY_SIZE_PCT, min(MAX_IDLE_OVERLAY_SIZE_PCT, overlay_size))

        def _clean_unit_float(raw: object, default: float) -> float:
            try:
                val = float(raw) if not isinstance(raw, bool) and raw is not None else default
            except (TypeError, ValueError):
                val = default
            return round(max(0.0, min(1.0, val)), 2)

        overlay_pos_x = _clean_unit_float(data.get('idleOverlayPosX'), DEFAULT_IDLE_OVERLAY_POS_X)
        overlay_pos_y = _clean_unit_float(data.get('idleOverlayPosY'), DEFAULT_IDLE_OVERLAY_POS_Y)

        try:
            raw_manual_min = data.get('manualDailyTargetMinutes', DEFAULT_MANUAL_DAILY_TARGET_MINUTES)
            manual_min = int(raw_manual_min) if not isinstance(raw_manual_min, bool) else DEFAULT_MANUAL_DAILY_TARGET_MINUTES
        except (TypeError, ValueError):
            manual_min = DEFAULT_MANUAL_DAILY_TARGET_MINUTES
        manual_min = max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, manual_min))

        raw_manual_targets = data.get('manualDailyTargets', {})
        manual_daily_targets: Dict[int, int] = {}
        if isinstance(raw_manual_targets, dict):
            for rk, rv in raw_manual_targets.items():
                try:
                    if isinstance(rk, bool) or isinstance(rv, bool):
                        continue
                    wd_k = int(rk)
                    mins_v = int(rv)
                    if 0 <= wd_k <= 6:
                        manual_daily_targets[wd_k] = max(
                            MIN_MANUAL_DAILY_TARGET_MINUTES,
                            min(MAX_MANUAL_DAILY_TARGET_MINUTES, mins_v),
                        )
                except (TypeError, ValueError):
                    continue

        raw_date_targets = data.get('dateDailyTargets', {})
        date_daily_targets: Dict[str, int] = {}
        if isinstance(raw_date_targets, dict):
            for rk, rv in raw_date_targets.items():
                if isinstance(rv, bool):
                    continue
                iso_k = _clean_iso_date(rk)
                if not iso_k:
                    continue
                try:
                    mins_v = int(rv)
                    date_daily_targets[iso_k] = max(
                        MIN_MANUAL_DAILY_TARGET_MINUTES,
                        min(MAX_MANUAL_DAILY_TARGET_MINUTES, mins_v),
                    )
                except (TypeError, ValueError):
                    continue

        raw_off_wd = data.get('offWeekdays', [])
        off_weekdays: List[int] = []
        if isinstance(raw_off_wd, list):
            off_weekdays = sorted({
                item for item in raw_off_wd
                if isinstance(item, int) and not isinstance(item, bool) and 0 <= item <= 6
            })[:_max_weekly_off_days_for_target(target_h)]

        raw_skipped = data.get('skippedDates', [])
        skipped_dates: List[str] = []
        if isinstance(raw_skipped, list):
            cleaned = {_clean_iso_date(item) for item in raw_skipped}
            skipped_dates = sorted(d for d in cleaned if d)

        raw_unskipped = data.get('unskippedDates', [])
        unskipped_dates: List[str] = []
        if isinstance(raw_unskipped, list):
            cleaned_un = {_clean_iso_date(item) for item in raw_unskipped}
            unskipped_dates = sorted(d for d in cleaned_un if d)

        try:
            raw_vol = data.get('soundVolume', DEFAULT_SOUND_VOLUME)
            sound_vol = int(raw_vol) if not isinstance(raw_vol, bool) else DEFAULT_SOUND_VOLUME
        except (TypeError, ValueError):
            sound_vol = DEFAULT_SOUND_VOLUME
        sound_vol = max(MIN_SOUND_VOLUME, min(MAX_SOUND_VOLUME, sound_vol))

        sound_preset = str(data.get('soundPreset', DEFAULT_SOUND_PRESET) or DEFAULT_SOUND_PRESET).strip().lower()
        if sound_preset not in VALID_SOUND_PRESETS:
            sound_preset = DEFAULT_SOUND_PRESET

        return cls(
            refresh_interval_seconds=refresh_sec,
            pill_display_mode=mode,
            browser_preference=browser,
            period_target_hours=target_h,
            intra_login=str(data.get('intraLogin', '') or '').strip(),
            attendo_token=str(data.get('attendoToken', '') or '').strip(),
            intra_cookie=str(data.get('intraCookie', '') or '').strip(),
            notifications_enabled=bool(data.get('notificationsEnabled', True)),
            goal_reached_notify=bool(data.get('goalReachedNotify', True)),
            almost_goal_enabled=bool(data.get('almostGoalEnabled', True)),
            almost_goal_minutes=almost_min,
            widget_x=wx if isinstance(wx, int) else None,
            widget_y=wy if isinstance(wy, int) else None,
            top_bar_mode=bool(data.get('topBarMode', True)),
            top_bar_x=tbx if isinstance(tbx, int) else None,
            position_locked=bool(data.get('positionLocked', False)),
            show_pill_eta=bool(data.get('showPillEta', True)),
            idle_flash_enabled=bool(data.get('idleFlashEnabled', False)),
            idle_flash_seconds=idle_sec,
            idle_overlay_enabled=bool(data.get('idleOverlayEnabled', True)),
            idle_overlay_color=normalize_hex_color(data.get('idleOverlayColor')),
            idle_overlay_opacity=overlay_opacity,
            idle_overlay_size_pct=overlay_size,
            idle_overlay_pos_x=overlay_pos_x,
            idle_overlay_pos_y=overlay_pos_y,
            manual_daily_target_enabled=bool(data.get('manualDailyTargetEnabled', False)),
            manual_daily_target_minutes=manual_min,
            manual_daily_targets=manual_daily_targets,
            date_daily_targets=date_daily_targets,
            off_weekdays=off_weekdays,
            skipped_dates=skipped_dates,
            unskipped_dates=unskipped_dates,
            skip_off_days_in_period=bool(data.get('skipOffDaysInPeriod', True)),
            silence_idle_on_off_days=bool(data.get('silenceIdleOnOffDays', True)),
            sound_enabled=bool(data.get('soundEnabled', DEFAULT_SOUND_ENABLED)),
            sound_volume=sound_vol,
            sound_preset=sound_preset,
            onboarding_completed=bool(data.get('onboardingCompleted', False)),
            language=normalize_lang(data.get('language', 'en')),
            period_start_weekday=period_wd,
            cached_period_start=_clean_iso_date(data.get('cachedPeriodStart')),
            cached_period_end=_clean_iso_date(data.get('cachedPeriodEnd')),
        )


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
