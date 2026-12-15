"""Pure draft state model for SettingsPanel (headless-testable)."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_COLOR,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_PERIOD_TARGET_HOURS,
    DEFAULT_SOUND_PRESET,
    MAX_IDLE_OVERLAY_OPACITY,
    MAX_IDLE_OVERLAY_SIZE_PCT,
    MAX_MANUAL_DAILY_TARGET_MINUTES,
    MAX_PERIOD_TARGET_HOURS,
    MAX_SOUND_VOLUME,
    MIN_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_SIZE_PCT,
    MIN_MANUAL_DAILY_TARGET_MINUTES,
    MIN_PERIOD_TARGET_HOURS,
    MIN_SOUND_VOLUME,
    VALID_SOUND_PRESETS,
)
from xattendo_widget.models import (
    UserConfig,
    VALID_BROWSERS,
    VALID_PILL_MODES,
    normalize_hex_color,
)


@dataclass
class SettingsDraft:
    """Editable draft snapshot of UserConfig fields edited in SettingsPanel."""

    pill_mode: str = "hms"
    browser_pref: str = "auto"
    period_start_weekday: Optional[int] = None
    period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS
    manual_enabled: bool = False
    manual_default_minutes: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES
    manual_daily_targets: Dict[int, int] = field(default_factory=dict)
    date_daily_targets: Dict[str, int] = field(default_factory=dict)
    off_weekdays: List[int] = field(default_factory=list)
    skipped_dates: List[str] = field(default_factory=list)
    unskipped_dates: List[str] = field(default_factory=list)
    overlay_color: str = DEFAULT_IDLE_OVERLAY_COLOR
    overlay_opacity: float = 0.25
    overlay_size_pct: int = 100
    overlay_pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X
    overlay_pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y
    sound_preset: str = DEFAULT_SOUND_PRESET
    sound_volume: int = 60

    @classmethod
    def from_config(cls, cfg: UserConfig) -> "SettingsDraft":
        return cls(
            pill_mode=(
                cfg.pill_display_mode
                if cfg.pill_display_mode in VALID_PILL_MODES
                else "hms"
            ),
            browser_pref=(
                cfg.browser_preference
                if cfg.browser_preference in VALID_BROWSERS
                else "auto"
            ),
            period_start_weekday=cfg.period_start_weekday,
            period_target_hours=max(
                MIN_PERIOD_TARGET_HOURS,
                min(
                    MAX_PERIOD_TARGET_HOURS,
                    float(cfg.period_target_hours or DEFAULT_PERIOD_TARGET_HOURS),
                ),
            ),
            manual_enabled=bool(cfg.manual_daily_target_enabled),
            manual_default_minutes=max(
                MIN_MANUAL_DAILY_TARGET_MINUTES,
                min(
                    MAX_MANUAL_DAILY_TARGET_MINUTES,
                    int(cfg.manual_daily_target_minutes),
                ),
            ),
            manual_daily_targets=dict(cfg.manual_daily_targets),
            date_daily_targets=dict(cfg.date_daily_targets),
            off_weekdays=list(cfg.off_weekdays),
            skipped_dates=list(cfg.skipped_dates),
            unskipped_dates=list(cfg.unskipped_dates),
            overlay_color=normalize_hex_color(cfg.idle_overlay_color),
            overlay_opacity=round(
                max(
                    MIN_IDLE_OVERLAY_OPACITY,
                    min(MAX_IDLE_OVERLAY_OPACITY, float(cfg.idle_overlay_opacity)),
                ),
                2,
            ),
            overlay_size_pct=max(
                MIN_IDLE_OVERLAY_SIZE_PCT,
                min(MAX_IDLE_OVERLAY_SIZE_PCT, int(cfg.idle_overlay_size_pct)),
            ),
            overlay_pos_x=round(max(0.0, min(1.0, float(cfg.idle_overlay_pos_x))), 2),
            overlay_pos_y=round(max(0.0, min(1.0, float(cfg.idle_overlay_pos_y))), 2),
            sound_preset=(
                cfg.sound_preset
                if cfg.sound_preset in VALID_SOUND_PRESETS
                else DEFAULT_SOUND_PRESET
            ),
            sound_volume=max(
                MIN_SOUND_VOLUME, min(MAX_SOUND_VOLUME, int(cfg.sound_volume))
            ),
        )

    def apply_to_config(self, cfg: UserConfig) -> None:
        cfg.pill_display_mode = (
            self.pill_mode if self.pill_mode in VALID_PILL_MODES else "hms"
        )
        cfg.browser_preference = (
            self.browser_pref if self.browser_pref in VALID_BROWSERS else "auto"
        )
        cfg.period_start_weekday = self.period_start_weekday
        cfg.period_target_hours = max(
            MIN_PERIOD_TARGET_HOURS,
            min(MAX_PERIOD_TARGET_HOURS, float(self.period_target_hours)),
        )
        cfg.manual_daily_target_enabled = bool(self.manual_enabled)
        cfg.manual_daily_target_minutes = max(
            MIN_MANUAL_DAILY_TARGET_MINUTES,
            min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(self.manual_default_minutes)),
        )
        cfg.manual_daily_targets = dict(self.manual_daily_targets)
        cfg.date_daily_targets = dict(self.date_daily_targets)
        cfg.off_weekdays = sorted(set(self.off_weekdays))
        cfg.skipped_dates = sorted(set(self.skipped_dates))
        cfg.unskipped_dates = sorted(set(self.unskipped_dates))
        cfg.idle_overlay_color = normalize_hex_color(self.overlay_color)
        cfg.idle_overlay_opacity = round(
            max(
                MIN_IDLE_OVERLAY_OPACITY,
                min(MAX_IDLE_OVERLAY_OPACITY, float(self.overlay_opacity)),
            ),
            2,
        )
        cfg.idle_overlay_size_pct = max(
            MIN_IDLE_OVERLAY_SIZE_PCT,
            min(MAX_IDLE_OVERLAY_SIZE_PCT, int(self.overlay_size_pct)),
        )
        cfg.idle_overlay_pos_x = round(max(0.0, min(1.0, float(self.overlay_pos_x))), 2)
        cfg.idle_overlay_pos_y = round(max(0.0, min(1.0, float(self.overlay_pos_y))), 2)
        cfg.sound_preset = (
            self.sound_preset
            if self.sound_preset in VALID_SOUND_PRESETS
            else DEFAULT_SOUND_PRESET
        )
        cfg.sound_volume = max(
            MIN_SOUND_VOLUME, min(MAX_SOUND_VOLUME, int(self.sound_volume))
        )
