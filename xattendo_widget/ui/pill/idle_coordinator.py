"""Pre-lock idle warning coordinator for PillWindow."""

import time
from typing import Optional

try:
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib
except (ImportError, ValueError):
    GLib = None

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    IDLE_FLASH_INTERVAL_MS,
    IDLE_SOUND_REPEAT_SECONDS,
)
from xattendo_widget.core.calculator import campus_today, is_date_skipped
from xattendo_widget.services.dev_logger import log_dev_event


def _round_opt(val: Optional[float]) -> Optional[float]:
    return round(val, 2) if val is not None else None


class IdleFlashCoordinator:
    """Coordinates pre-lock idle threshold checks, pulsing visuals, overlay, and sound."""

    def __init__(self, pill) -> None:
        self.pill = pill
        self.flashing: bool = False
        self.phase: bool = False
        self.flash_source_id: Optional[int] = None
        self.last_sound_mono: float = 0.0
        self._last_suppress_reason: Optional[str] = None
        self._last_diag: dict = {}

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
        diag_fn = getattr(self.pill._idle_monitor, "get_idle_diagnostics", None)
        if callable(diag_fn):
            diag = diag_fn()
            self._last_diag = diag
            self._maybe_log_idle_heartbeat(diag)
            return diag["effective"]
        return self.pill._idle_monitor.get_idle_seconds()

    def _maybe_log_idle_heartbeat(self, diag: dict) -> None:
        eff = diag.get("effective")
        ev = diag.get("event_idle")
        xss = diag.get("xss_idle")
        mut = diag.get("mutter_idle")
        payload = {
            "effective": _round_opt(eff),
            "source": diag.get("source"),
            "event_idle": _round_opt(ev),
            "xss_idle": _round_opt(xss),
            "mutter_idle": _round_opt(mut),
            "raw_input_active": diag.get("raw_input_active"),
            "threshold": self.threshold_seconds(),
            "flashing": self.flashing,
        }
        diverged = (
            ev is not None
            and (
                (xss is not None and abs(ev - xss) >= 5.0)
                or (mut is not None and abs(ev - mut) >= 5.0)
            )
        )
        if diverged:
            log_dev_event(
                "idle",
                "source_divergence",
                payload,
                throttle_key="idle_divergence",
                min_interval_sec=5.0,
            )
        elif eff is not None and eff >= 30.0:
            log_dev_event(
                "idle",
                "heartbeat",
                payload,
                throttle_key="idle_heartbeat",
                min_interval_sec=15.0,
            )

    def _record_suppression(self, reason: Optional[str]) -> None:
        if reason == self._last_suppress_reason:
            return
        self._last_suppress_reason = reason
        if reason is not None:
            log_dev_event(
                "idle",
                "suppressed",
                {
                    "reason": reason,
                    "effective": _round_opt(self._last_diag.get("effective")),
                    "threshold": self.threshold_seconds(),
                },
            )

    def should_flash(self, locked_now: bool) -> bool:
        cfg = self.pill.config_service.config
        if not cfg.idle_flash_enabled:
            self._record_suppression("disabled")
            return False
        if locked_now:
            self._record_suppression("locked_now")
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
            self._record_suppression("off_day")
            return False
        if (
            self.pill._x11_monitor is not None
            and self.pill._x11_monitor.screensaver_active
        ):
            reconcile_fn = getattr(
                self.pill._x11_monitor, "reconcile_screensaver_active", None
            )
            still_active = (
                reconcile_fn(force_clear_if_unlocked=False)
                if callable(reconcile_fn)
                else True
            )
            if still_active:
                self._record_suppression("screensaver_active")
                return False
        if self.pill._hidden_by_env and not cfg.idle_overlay_enabled:
            self._record_suppression("hidden_by_env")
            return False
        idle_sec = self.effective_idle_seconds()
        if idle_sec is None:
            self._record_suppression("idle_unavailable")
            return False
        if idle_sec < self.threshold_seconds():
            self._last_suppress_reason = None
            return False
        self._last_suppress_reason = None
        return True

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
            played = self.pill.sound_service.play_alert(
                cfg.sound_enabled, cfg.sound_volume, kind=cfg.sound_preset
            )
            log_dev_event(
                "idle",
                "sound_played" if played else "sound_failed",
                {"preset": cfg.sound_preset, "volume": cfg.sound_volume},
            )
            if played:
                self.last_sound_mono = now_mono

    def start(self) -> None:
        if self.flashing:
            return
        self.flashing = True
        self.phase = True
        cfg = self.pill.config_service.config
        log_dev_event(
            "idle",
            "flash_start",
            {
                "threshold": self.threshold_seconds(),
                "overlay_enabled": cfg.idle_overlay_enabled,
                "sound_enabled": cfg.sound_enabled,
                "hidden_by_env": self.pill._hidden_by_env,
                "diag": {
                    k: (_round_opt(v) if isinstance(v, float) else v)
                    for k, v in self._last_diag.items()
                },
            },
        )
        self.apply_visuals()
        self.maybe_play_sound()
        if self.flash_source_id is None:
            self.flash_source_id = GLib.timeout_add(IDLE_FLASH_INTERVAL_MS, self.step)

    def stop(self, reason: str = "cleared") -> None:
        if self.flash_source_id is not None:
            GLib.source_remove(self.flash_source_id)
            self.flash_source_id = None
        if not self.flashing:
            return
        self.flashing = False
        self.phase = False
        self.last_sound_mono = 0.0
        log_dev_event("idle", "flash_stop", {"reason": reason})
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
            self.stop(reason="step_check")
            return False
        self.phase = not self.phase
        self.apply_visuals()
        self.maybe_play_sound()
        return True

    def on_user_activity(self) -> None:
        self.pill._idle_monitor.record_activity()
        if (
            self.pill._x11_monitor is not None
            and self.pill._x11_monitor.screensaver_active
        ):
            local = self.pill._current_local_for_ui()
            locked_now = bool(
                local and local.current_session and local.current_session.locked_now
            )
            if not locked_now:
                self.pill._x11_monitor.reconcile_screensaver_active(
                    force_clear_if_unlocked=True
                )
        if self.flashing and self.pill.simulate != "idle":
            self.stop(reason="user_activity")
