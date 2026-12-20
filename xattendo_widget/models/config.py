"""User configuration dataclass and serialization helpers."""

from dataclasses import dataclass, field
import datetime
import math
from typing import Dict, List, Optional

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
from xattendo_widget.models.colors import normalize_hex_color

VALID_PILL_MODES = ("hms", "hours", "period_pct")
VALID_BROWSERS = ("auto", "brave", "firefox", "chrome", "none")


def _max_weekly_off_days_for_target(target_hours: float) -> int:
    eff = max(
        MIN_PERIOD_TARGET_HOURS, float(target_hours or DEFAULT_PERIOD_TARGET_HOURS)
    )
    req = min(7, max(1, math.ceil(eff / 24.0)))
    return max(0, 7 - req)


def _clamp_int(
    raw: object, default: int, low: int, high: int, *, reject_bool: bool = False
) -> int:
    try:
        if reject_bool and isinstance(raw, bool):
            val = default
        else:
            val = int(raw)
    except (TypeError, ValueError):
        val = default
    return max(low, min(high, val))


def _clamp_float(
    raw: object,
    default: float,
    low: float,
    high: float,
    *,
    reject_bool: bool = False,
    ndigits: Optional[int] = None
) -> float:
    try:
        if (reject_bool and isinstance(raw, bool)) or raw is None:
            val = default
        else:
            val = float(raw)
    except (TypeError, ValueError):
        val = default
    clamped = max(low, min(high, val))
    return round(clamped, ndigits) if ndigits is not None else clamped


def _clean_iso_date(raw: object) -> str:
    if not isinstance(raw, str):
        return ""
    text = raw.strip()
    if len(text) < 10:
        return ""
    try:
        return datetime.date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return ""


def _parse_choice(raw: object, valid: tuple, default: str) -> str:
    value = str(raw or default).strip().lower()
    return value if value in valid else default


def _parse_date_list(raw: object) -> List[str]:
    if not isinstance(raw, list):
        return []
    cleaned = {_clean_iso_date(item) for item in raw}
    return sorted(d for d in cleaned if d)


def _parse_weekday_targets(raw: object) -> Dict[int, int]:
    targets: Dict[int, int] = {}
    if not isinstance(raw, dict):
        return targets
    for rk, rv in raw.items():
        if isinstance(rk, bool) or isinstance(rv, bool):
            continue
        try:
            wd_k = int(rk)
            mins_v = int(rv)
        except (TypeError, ValueError):
            continue
        if 0 <= wd_k <= 6:
            targets[wd_k] = max(
                MIN_MANUAL_DAILY_TARGET_MINUTES,
                min(MAX_MANUAL_DAILY_TARGET_MINUTES, mins_v),
            )
    return targets


def _parse_date_targets(raw: object) -> Dict[str, int]:
    targets: Dict[str, int] = {}
    if not isinstance(raw, dict):
        return targets
    for rk, rv in raw.items():
        if isinstance(rv, bool):
            continue
        iso_k = _clean_iso_date(rk)
        if not iso_k:
            continue
        try:
            mins_v = int(rv)
        except (TypeError, ValueError):
            continue
        targets[iso_k] = max(
            MIN_MANUAL_DAILY_TARGET_MINUTES,
            min(MAX_MANUAL_DAILY_TARGET_MINUTES, mins_v),
        )
    return targets


def _parse_display_fields(data: dict) -> dict:
    wx = data.get("widgetX")
    wy = data.get("widgetY")
    tbx = data.get("topBarX")
    return {
        "pill_display_mode": _parse_choice(
            data.get("pillDisplayMode", "hms"), VALID_PILL_MODES, "hms"
        ),
        "widget_x": wx if isinstance(wx, int) else None,
        "widget_y": wy if isinstance(wy, int) else None,
        "top_bar_mode": bool(data.get("topBarMode", True)),
        "top_bar_x": tbx if isinstance(tbx, int) else None,
        "position_locked": bool(data.get("positionLocked", False)),
        "show_pill_eta": bool(data.get("showPillEta", True)),
        "show_locked_time": bool(data.get("showLockedTime", True)),
        "onboarding_completed": bool(data.get("onboardingCompleted", False)),
        "language": normalize_lang(data.get("language", "en")),
    }


def _parse_account_fields(data: dict) -> dict:
    return {
        "refresh_interval_seconds": _clamp_int(
            data.get("refreshIntervalSeconds", DEFAULT_REFRESH_INTERVAL),
            DEFAULT_REFRESH_INTERVAL,
            30,
            600,
        ),
        "browser_preference": _parse_choice(
            data.get("browserPreference", "auto"), VALID_BROWSERS, "auto"
        ),
        "intra_login": str(data.get("intraLogin", "") or "").strip(),
        "attendo_token": str(data.get("attendoToken", "") or "").strip(),
        "intra_cookie": str(data.get("intraCookie", "") or "").strip(),
        "cached_period_start": _clean_iso_date(data.get("cachedPeriodStart")),
        "cached_period_end": _clean_iso_date(data.get("cachedPeriodEnd")),
    }


def _parse_goal_schedule_fields(data: dict) -> dict:
    target_h = _clamp_float(
        data.get("periodTargetHours", DEFAULT_PERIOD_TARGET_HOURS),
        DEFAULT_PERIOD_TARGET_HOURS,
        MIN_PERIOD_TARGET_HOURS,
        MAX_PERIOD_TARGET_HOURS,
    )
    raw_wd = data.get("periodStartWeekday")
    period_wd: Optional[int] = (
        raw_wd
        if isinstance(raw_wd, int) and not isinstance(raw_wd, bool) and 0 <= raw_wd <= 6
        else None
    )
    raw_off = data.get("offWeekdays", [])
    off_weekdays: List[int] = []
    if isinstance(raw_off, list):
        off_weekdays = sorted(
            {
                item
                for item in raw_off
                if isinstance(item, int)
                and not isinstance(item, bool)
                and 0 <= item <= 6
            }
        )[: _max_weekly_off_days_for_target(target_h)]
    return {
        "period_target_hours": target_h,
        "period_start_weekday": period_wd,
        "manual_daily_target_enabled": bool(
            data.get("manualDailyTargetEnabled", False)
        ),
        "manual_daily_target_minutes": _clamp_int(
            data.get("manualDailyTargetMinutes", DEFAULT_MANUAL_DAILY_TARGET_MINUTES),
            DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
            MIN_MANUAL_DAILY_TARGET_MINUTES,
            MAX_MANUAL_DAILY_TARGET_MINUTES,
            reject_bool=True,
        ),
        "manual_daily_targets": _parse_weekday_targets(
            data.get("manualDailyTargets", {})
        ),
        "date_daily_targets": _parse_date_targets(data.get("dateDailyTargets", {})),
        "off_weekdays": off_weekdays,
        "skipped_dates": _parse_date_list(data.get("skippedDates", [])),
        "unskipped_dates": _parse_date_list(data.get("unskippedDates", [])),
        "skip_off_days_in_period": bool(data.get("skipOffDaysInPeriod", True)),
        "silence_idle_on_off_days": bool(data.get("silenceIdleOnOffDays", True)),
    }


def _parse_alert_overlay_fields(data: dict) -> dict:
    return {
        "notifications_enabled": bool(data.get("notificationsEnabled", True)),
        "goal_reached_notify": bool(data.get("goalReachedNotify", True)),
        "almost_goal_enabled": bool(data.get("almostGoalEnabled", True)),
        "almost_goal_minutes": _clamp_int(
            data.get("almostGoalMinutes", DEFAULT_ALMOST_GOAL_MINUTES),
            DEFAULT_ALMOST_GOAL_MINUTES,
            5,
            120,
        ),
        "idle_flash_enabled": bool(data.get("idleFlashEnabled", False)),
        "idle_flash_seconds": _clamp_int(
            data.get("idleFlashSeconds", DEFAULT_IDLE_FLASH_SECONDS),
            DEFAULT_IDLE_FLASH_SECONDS,
            MIN_IDLE_FLASH_SECONDS,
            MAX_IDLE_FLASH_SECONDS,
            reject_bool=True,
        ),
        "idle_overlay_enabled": bool(data.get("idleOverlayEnabled", True)),
        "idle_overlay_color": normalize_hex_color(data.get("idleOverlayColor")),
        "idle_overlay_opacity": _clamp_float(
            data.get("idleOverlayOpacity", DEFAULT_IDLE_OVERLAY_OPACITY),
            DEFAULT_IDLE_OVERLAY_OPACITY,
            MIN_IDLE_OVERLAY_OPACITY,
            MAX_IDLE_OVERLAY_OPACITY,
            reject_bool=True,
            ndigits=2,
        ),
        "idle_overlay_size_pct": _clamp_int(
            data.get("idleOverlaySizePct", DEFAULT_IDLE_OVERLAY_SIZE_PCT),
            DEFAULT_IDLE_OVERLAY_SIZE_PCT,
            MIN_IDLE_OVERLAY_SIZE_PCT,
            MAX_IDLE_OVERLAY_SIZE_PCT,
            reject_bool=True,
        ),
        "idle_overlay_pos_x": _clamp_float(
            data.get("idleOverlayPosX"),
            DEFAULT_IDLE_OVERLAY_POS_X,
            0.0,
            1.0,
            reject_bool=True,
            ndigits=2,
        ),
        "idle_overlay_pos_y": _clamp_float(
            data.get("idleOverlayPosY"),
            DEFAULT_IDLE_OVERLAY_POS_Y,
            0.0,
            1.0,
            reject_bool=True,
            ndigits=2,
        ),
        "sound_enabled": bool(data.get("soundEnabled", DEFAULT_SOUND_ENABLED)),
        "sound_volume": _clamp_int(
            data.get("soundVolume", DEFAULT_SOUND_VOLUME),
            DEFAULT_SOUND_VOLUME,
            MIN_SOUND_VOLUME,
            MAX_SOUND_VOLUME,
            reject_bool=True,
        ),
        "sound_preset": _parse_choice(
            data.get("soundPreset", DEFAULT_SOUND_PRESET),
            VALID_SOUND_PRESETS,
            DEFAULT_SOUND_PRESET,
        ),
    }


@dataclass
class UserConfig:
    refresh_interval_seconds: int = DEFAULT_REFRESH_INTERVAL
    pill_display_mode: str = "hms"
    browser_preference: str = "auto"
    period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS
    intra_login: str = ""
    attendo_token: str = ""
    intra_cookie: str = ""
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
    show_locked_time: bool = True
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
    language: str = "en"
    period_start_weekday: Optional[int] = None
    cached_period_start: str = ""
    cached_period_end: str = ""

    def to_dict(self) -> dict:
        return {
            "refreshIntervalSeconds": self.refresh_interval_seconds,
            "pillDisplayMode": self.pill_display_mode,
            "browserPreference": self.browser_preference,
            "periodTargetHours": max(
                MIN_PERIOD_TARGET_HOURS,
                min(
                    MAX_PERIOD_TARGET_HOURS,
                    float(self.period_target_hours or DEFAULT_PERIOD_TARGET_HOURS),
                ),
            ),
            "intraLogin": self.intra_login,
            "attendoToken": self.attendo_token,
            "intraCookie": self.intra_cookie,
            "notificationsEnabled": self.notifications_enabled,
            "goalReachedNotify": self.goal_reached_notify,
            "almostGoalEnabled": self.almost_goal_enabled,
            "almostGoalMinutes": self.almost_goal_minutes,
            "widgetX": self.widget_x,
            "widgetY": self.widget_y,
            "topBarMode": self.top_bar_mode,
            "topBarX": self.top_bar_x,
            "positionLocked": self.position_locked,
            "showPillEta": self.show_pill_eta,
            "showLockedTime": self.show_locked_time,
            "idleFlashEnabled": self.idle_flash_enabled,
            "idleFlashSeconds": self.idle_flash_seconds,
            "idleOverlayEnabled": self.idle_overlay_enabled,
            "idleOverlayColor": normalize_hex_color(self.idle_overlay_color),
            "idleOverlayOpacity": round(float(self.idle_overlay_opacity), 2),
            "idleOverlaySizePct": int(self.idle_overlay_size_pct),
            "idleOverlayPosX": round(
                max(0.0, min(1.0, float(self.idle_overlay_pos_x))), 2
            ),
            "idleOverlayPosY": round(
                max(0.0, min(1.0, float(self.idle_overlay_pos_y))), 2
            ),
            "manualDailyTargetEnabled": self.manual_daily_target_enabled,
            "manualDailyTargetMinutes": int(self.manual_daily_target_minutes),
            "manualDailyTargets": {
                str(int(k)): max(
                    MIN_MANUAL_DAILY_TARGET_MINUTES,
                    min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(v)),
                )
                for k, v in sorted(self.manual_daily_targets.items())
                if isinstance(k, int)
                and not isinstance(k, bool)
                and 0 <= k <= 6
                and isinstance(v, int)
                and not isinstance(v, bool)
            },
            "dateDailyTargets": {
                str(k)[:10]: max(
                    MIN_MANUAL_DAILY_TARGET_MINUTES,
                    min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(v)),
                )
                for k, v in sorted(self.date_daily_targets.items())
                if isinstance(k, str)
                and len(k.strip()) >= 10
                and isinstance(v, int)
                and not isinstance(v, bool)
            },
            "offWeekdays": sorted(
                {
                    int(d)
                    for d in self.off_weekdays
                    if isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6
                }
            )[: _max_weekly_off_days_for_target(self.period_target_hours)],
            "skippedDates": sorted(
                {
                    str(d)[:10]
                    for d in self.skipped_dates
                    if isinstance(d, str) and len(d.strip()) >= 10
                }
            ),
            "unskippedDates": sorted(
                {
                    str(d)[:10]
                    for d in self.unskipped_dates
                    if isinstance(d, str) and len(d.strip()) >= 10
                }
            ),
            "skipOffDaysInPeriod": self.skip_off_days_in_period,
            "silenceIdleOnOffDays": self.silence_idle_on_off_days,
            "soundEnabled": self.sound_enabled,
            "soundVolume": int(self.sound_volume),
            "soundPreset": (
                self.sound_preset
                if self.sound_preset in VALID_SOUND_PRESETS
                else DEFAULT_SOUND_PRESET
            ),
            "onboardingCompleted": self.onboarding_completed,
            "language": normalize_lang(self.language),
            "periodStartWeekday": self.period_start_weekday,
            "cachedPeriodStart": self.cached_period_start,
            "cachedPeriodEnd": self.cached_period_end,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "UserConfig":
        kwargs = {}
        kwargs.update(_parse_display_fields(data))
        kwargs.update(_parse_account_fields(data))
        kwargs.update(_parse_goal_schedule_fields(data))
        kwargs.update(_parse_alert_overlay_fields(data))
        return cls(**kwargs)
