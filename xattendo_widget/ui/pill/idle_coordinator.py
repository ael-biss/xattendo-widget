"""Pre-lock idle warning coordinator for PillWindow."""

import time
from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    IDLE_FLASH_INTERVAL_MS,
    IDLE_SOUND_REPEAT_SECONDS,
)
from xattendo_widget.core.calculator import campus_today, is_date_skipped


class IdleFlashCoordinator:
    """Coordinates pre-lock idle threshold checks, pulsing visuals, overlay, and sound."""

    def __init__(self, pill) -> None:
        self.pill = pill
        self.flashing: bool = False
        self.phase: bool = False
        self.flash_source_id: Optional[int] = None
        self.last_sound_mono: float = 0.0

    def preview_overlay(
        self,
        color_hex: str,
        opacity: float,
        size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT,
        pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X,
        pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y,
    ) -> None:
        self.pill.idle_overlay.preview(
            color_hex, opacity, size_pct=size_pct, pos_x=pos_x, pos_y=pos_y
        )

    def threshold_seconds(self) -> float:
        return float(self.pill.config_service.config.idle_flash_seconds)

    def effective_idle_seconds(self) -> Optional[float]:
        if self.pill.simulate == "idle":
            return self.threshold_seconds() + 5.0
        if self.pill.simulate is not None:
            return 0.0
        return self.pill._idle_monitor.get_idle_seconds()

    def should_flash(self, locked_now: bool) -> bool:
        cfg = self.pill.config_service.config
        if not cfg.idle_flash_enabled or locked_now:
            return False
        if (
            self.pill.simulate != "idle"
            and cfg.silence_idle_on_off_days
            and is_date_skipped(
                campus_today(),
                cfg.off_weekdays,
                cfg.skipped_dates,
                cfg.unskipped_dates,
            )
        ):
            return False
        if (
            self.pill._x11_monitor is not None
            and self.pill._x11_monitor.screensaver_active
        ):
            return False
        if self.pill._hidden_by_env and not cfg.idle_overlay_enabled:
            return False
        idle_sec = self.effective_idle_seconds()
        return idle_sec is not None and idle_sec >= self.threshold_seconds()

    def apply_visuals(self) -> None:
        ctx = self.pill.pill.get_style_context()
        cfg = self.pill.config_service.config
        if not self.flashing:
            ctx.remove_class("idle-warning")
            ctx.remove_class("idle-flash-on")
            self.pill.ring_widget.set_state(
                self.pill._ring_base_fraction, self.pill._ring_base_state
            )
            self.pill.idle_overlay.hide_flash()
            return
        ctx.add_class("idle-warning")
        if self.phase:
            ctx.add_class("idle-flash-on")
            self.pill.ring_widget.set_state(
                self.pill._ring_base_fraction, "alert_bright"
            )
        else:
            ctx.remove_class("idle-flash-on")
            self.pill.ring_widget.set_state(self.pill._ring_base_fraction, "alert")

        if cfg.idle_overlay_enabled:
            self.pill.idle_overlay.show_flash(
                cfg.idle_overlay_color,
                cfg.idle_overlay_opacity,
                self.phase,
                size_pct=cfg.idle_overlay_size_pct,
                pos_x=cfg.idle_overlay_pos_x,
                pos_y=cfg.idle_overlay_pos_y,
            )
        else:
            self.pill.idle_overlay.hide_flash()

    def maybe_play_sound(self) -> None:
        if self.pill.simulate == "idle":
            return
        cfg = self.pill.config_service.config
        if not cfg.sound_enabled:
            return
        now_mono = time.monotonic()
        if (now_mono - self.last_sound_mono) >= IDLE_SOUND_REPEAT_SECONDS:
            if self.pill.sound_service.play_alert(
                cfg.sound_enabled, cfg.sound_volume, kind=cfg.sound_preset
            ):
                self.last_sound_mono = now_mono

    def start(self) -> None:
        if self.flashing:
            return
        self.flashing = True
        self.phase = True
        self.apply_visuals()
        self.maybe_play_sound()
        if self.flash_source_id is None:
            self.flash_source_id = GLib.timeout_add(IDLE_FLASH_INTERVAL_MS, self.step)

    def stop(self) -> None:
        if self.flash_source_id is not None:
            GLib.source_remove(self.flash_source_id)
            self.flash_source_id = None
        if not self.flashing:
            return
        self.flashing = False
        self.phase = False
        self.last_sound_mono = 0.0
        self.apply_visuals()

    def step(self) -> bool:
        if not self.flashing:
            self.flash_source_id = None
            return False
        local = self.pill._current_local_for_ui()
        locked_now = bool(
            local and local.current_session and local.current_session.locked_now
        )
        if not self.should_flash(locked_now):
            self.flash_source_id = None
            self.stop()
            return False
        self.phase = not self.phase
        self.apply_visuals()
        self.maybe_play_sound()
        return True

    def on_user_activity(self) -> None:
        self.pill._idle_monitor.record_activity()
        if self.flashing and self.pill.simulate != "idle":
            self.stop()
