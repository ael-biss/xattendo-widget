"""Always-on-top draggable desktop pill widget and GNOME Top Bar overlay controller."""

import datetime
import os
import sys
import time
from typing import Callable, Optional, Set, Tuple

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    UPDATE_POLL_INTERVAL_SECONDS,
)
from xattendo_widget.core.calculator import build_simulated_local_and_linked
from xattendo_widget.i18n import is_rtl
from xattendo_widget.models import (
    DailyTargetProgress,
    LinkedAccountsState,
    LocalTrackerSnapshot,
    UserConfig,
)
from xattendo_widget.services.account_linker import AccountLinker
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.desktop_entry import ensure_desktop_entry
from xattendo_widget.services.idle_monitor import IdleMonitor
from xattendo_widget.services.session_tracker import SessionTracker
from xattendo_widget.services.sound_service import SoundService
from xattendo_widget.services.system_service import SystemService
from xattendo_widget.services.update_service import UpdateInfo, UpdateService
from xattendo_widget.services.x11_topbar import X11TopBarInputMonitor, is_x11_session
from xattendo_widget.ui.pill.chrome import (
    build_pill_ui_and_windows,
    init_pill_state,
    on_pill_config_changed,
    update_pill_env_visibility,
)
from xattendo_widget.ui.pill.idle_coordinator import IdleFlashCoordinator
from xattendo_widget.ui.pill.positioning import PillPositionController
from xattendo_widget.ui.pill.runtime import resolve_local_for_ui, run_pill_tick
from xattendo_widget.ui.pill.scheduler import SyncUpdateScheduler
from xattendo_widget.ui.styles import apply_rtl_layout


class PillWindow(Gtk.Window):
    def __init__(
        self,
        config_service: ConfigService,
        session_tracker: SessionTracker,
        account_linker: AccountLinker,
        system_service: SystemService,
        update_service: Optional[UpdateService] = None,
        simulate: Optional[str] = None,
        on_top_bar_mode_changed: Optional[Callable[[bool], None]] = None,
        initial_linked: Optional[LinkedAccountsState] = None,
        initial_triggered_events: Optional[Set[str]] = None,
        check_updates: bool = True,
        idle_monitor: Optional[IdleMonitor] = None,
        sound_service: Optional[SoundService] = None,
    ) -> None:
        self._top_bar_mode = (
            bool(config_service.config.top_bar_mode) and is_x11_session()
        )
        win_type = (
            Gtk.WindowType.POPUP if self._top_bar_mode else Gtk.WindowType.TOPLEVEL
        )
        super().__init__(type=win_type)
        self._cleaned_up = False
        self.positioner = PillPositionController(self)
        self.idle_coordinator = IdleFlashCoordinator(self)
        self.scheduler = SyncUpdateScheduler(self)

        self.config_service = config_service
        self.session_tracker = session_tracker
        self.account_linker = account_linker
        self.system_service = system_service
        self.update_service = update_service or UpdateService()
        self.sound_service = sound_service or SoundService()
        self.simulate = simulate
        self.on_top_bar_mode_changed = on_top_bar_mode_changed

        init_pill_state(self, initial_linked, initial_triggered_events, idle_monitor)
        build_pill_ui_and_windows(self)
        if is_x11_session():
            self._x11_monitor = X11TopBarInputMonitor(
                on_button_press=self._on_raw_button_press,
                on_button_release=self._on_raw_button_release,
                on_motion=self._on_raw_motion,
                on_screensaver_changed=self._on_screensaver_changed,
                on_activity=self._on_user_activity,
                activity_only=not self._top_bar_mode,
                on_disconnected=lambda: self._idle_monitor.set_raw_input_active(False),
            )
            if self._x11_monitor.start():
                self._idle_monitor.set_raw_input_active(True)
            else:
                self._x11_monitor = None
                self._idle_monitor.set_raw_input_active(False)
                if self._top_bar_mode:
                    self.config_service.config.top_bar_mode = False
                    self.config_service.save(notify=False)
                    if self.on_top_bar_mode_changed:
                        GLib.idle_add(self.on_top_bar_mode_changed, False)

        self.show_all()
        pill_ltr = [self.time_lbl, self.eta_lbl]
        if getattr(self, "dev_badge", None) is not None:
            pill_ltr.append(self.dev_badge)
        apply_rtl_layout(
            self,
            is_rtl(self.config_service.config.language),
            ltr_widgets=tuple(pill_ltr),
        )
        GLib.idle_add(self._apply_initial_position)

        if self.simulate:
            self.local_snapshot, self.linked_state = build_simulated_local_and_linked(
                self.simulate
            )
        else:
            self.local_snapshot = self.session_tracker.poll(
                closing=False,
                period_bounds=self._resolved_period_bounds(),
                onboarding_completed=self.config_service.config.onboarding_completed,
            )
            self._last_poll_mono = time.monotonic()
            if self.linked_state is None:
                self.sync_accounts()

        self._on_tick()
        self._tick_source_id = GLib.timeout_add_seconds(1, self._on_tick)
        self._schedule_account_sync()

        if self.update_service.is_configured and not self.simulate:
            if check_updates:
                self._trigger_update_check()
            self._update_check_source_id = GLib.timeout_add_seconds(
                UPDATE_POLL_INTERVAL_SECONDS,
                self._on_periodic_update_check,
            )
            self.update_service.start_push_listener(self._on_startup_update_check)
        elif self.simulate == "update":
            sim_info = UpdateInfo(
                version="9.9.9",
                download_url="simulate://update",
                notes="• Universal browser login\n• Crisp vector icons\n• Daily goal finish ETA",
                mandatory=True,
            )
            GLib.idle_add(self._apply_pending_update, sim_info)

        if not self.simulate and not self.config_service.config.onboarding_completed:
            self._onboarding_timer_id = GLib.timeout_add(
                500, self._maybe_show_onboarding
            )

    def _maybe_show_onboarding(self) -> bool:
        self._onboarding_timer_id = None
        if not self.config_service.config.onboarding_completed:
            cal_pending = bool(
                self.local_snapshot and self.local_snapshot.calibration_pending
            )
            self.onboarding_win.open_guide(0, calibration_pending=cal_pending)
        return False

    def cleanup(self) -> None:
        self._cleaned_up = True
        self.island_animator.cleanup()
        self._stop_idle_flash()
        if self._tick_source_id is not None:
            GLib.source_remove(self._tick_source_id)
            self._tick_source_id = None
        if self._sync_source_id is not None:
            GLib.source_remove(self._sync_source_id)
            self._sync_source_id = None
        if self._onboarding_timer_id is not None:
            GLib.source_remove(self._onboarding_timer_id)
            self._onboarding_timer_id = None
        if self._update_check_source_id is not None:
            GLib.source_remove(self._update_check_source_id)
            self._update_check_source_id = None
        if self._x11_monitor is not None:
            self._x11_monitor.stop()
            self._x11_monitor = None
        self._idle_monitor.set_raw_input_active(False)
        self.update_service.stop_push_listener()
        self._idle_monitor.stop()
        if not self.simulate:
            try:
                self.session_tracker.poll(
                    closing=False,
                    period_bounds=self._resolved_period_bounds(),
                )
            except Exception:
                pass
        self.config_service.unsubscribe(self._on_config_changed)
        self.idle_overlay.cleanup()
        self.onboarding_win.destroy()
        self.web_login_win.destroy()
        self.popup_win.destroy()
        self.history_win.destroy()
        self.destroy()

    def _on_web_credentials_captured(
        self, _attendo_token: str, _intra_cookie: str
    ) -> None:
        self.settings_win.sync_captured_credentials()
        self.sync_accounts(force=True)

    def clear_cookies_and_sync(self) -> None:
        cfg = self.config_service.config
        cfg.attendo_token = ""
        cfg.intra_cookie = ""
        cfg.cached_period_start = ""
        cfg.cached_period_end = ""
        self.config_service.save(notify=False)
        self.settings_win.sync_captured_credentials()
        self.web_login_win.clear_cookies(on_done=lambda: self.sync_accounts(force=True))

    def request_recalibration(self) -> None:
        if self.simulate:
            return
        self.session_tracker.request_manual_calibration()
        self.local_snapshot = self.session_tracker.poll(
            closing=False,
            period_bounds=self._resolved_period_bounds(),
            onboarding_completed=self.config_service.config.onboarding_completed,
        )
        self._last_poll_mono = time.monotonic()
        self._on_tick()

    def dismiss_calibration_banner(self) -> None:
        if self.simulate:
            return
        self.session_tracker.dismiss_calibration_banner()
        self.local_snapshot = self.session_tracker.poll(
            closing=False,
            period_bounds=self._resolved_period_bounds(),
            onboarding_completed=self.config_service.config.onboarding_completed,
        )
        self._last_poll_mono = time.monotonic()
        self._on_tick()

    def _schedule_account_sync(self) -> None:
        self.scheduler.schedule_account_sync()

    def _on_sync_timer(self) -> bool:
        return self.scheduler.on_sync_timer()

    def _resolved_period_bounds(self) -> Tuple[datetime.date, datetime.date]:
        return self.scheduler.resolved_period_bounds()

    def sync_accounts(self, force: bool = False) -> None:
        self.scheduler.sync_accounts(force=force)

    def _on_accounts_synced(
        self, state: LinkedAccountsState, gen: Optional[int] = None
    ) -> bool:
        return self.scheduler.on_accounts_synced(state, gen)

    def _handle_top_bar_mode_changed(self, enabled: bool) -> bool:
        if self.on_top_bar_mode_changed:
            self.on_top_bar_mode_changed(enabled)
        return False

    def reload_app(self) -> None:
        if self._x11_monitor is not None:
            self._x11_monitor.stop()
            self._x11_monitor = None
        self.update_service.stop_push_listener()
        os.execv(sys.executable, [sys.executable] + sys.argv)

    def quit_app(self) -> None:
        if not self.simulate:
            ensure_desktop_entry()
        Gtk.main_quit()

    def _trigger_update_check(self) -> None:
        self.scheduler.trigger_update_check()

    def _maybe_check_updates(self, min_interval: float) -> None:
        self.scheduler.maybe_check_updates(min_interval)

    def _on_manual_refresh(self) -> None:
        self.scheduler.on_manual_refresh()

    def _on_workstation_unlocked(self) -> bool:
        return self.scheduler.on_workstation_unlocked()

    def _on_periodic_update_check(self) -> bool:
        return self.scheduler.on_periodic_update_check()

    def restart_after_update(self) -> bool:
        if self._x11_monitor is not None:
            self._x11_monitor.stop()
            self._x11_monitor = None
        self.update_service.stop_push_listener()
        self.update_service.restart_installed()
        return False

    def _on_startup_update_check(
        self,
        remote_version: Optional[str],
        download_url: Optional[str],
        _error: Optional[str],
    ) -> None:
        self.scheduler.on_startup_update_check(remote_version, download_url, _error)

    def _apply_pending_update(self, info: UpdateInfo) -> bool:
        if self._cleaned_up:
            return False
        return self.scheduler.apply_pending_update(info)

    def _on_config_changed(self, cfg: UserConfig) -> None:
        on_pill_config_changed(self, cfg)

    def _get_monitor_metrics(self) -> Tuple[Gdk.Rectangle, int]:
        return self.positioner.get_monitor_metrics()

    def _top_bar_y(self) -> int:
        return self.positioner.top_bar_y()

    def _move_to(self, x: int, y: int) -> None:
        self.positioner.move_to(x, y)

    def get_screen_rect(self) -> Tuple[int, int, int, int]:
        return self.positioner.get_screen_rect()

    def _clamp_position(self, x: int, y: int) -> Tuple[int, int]:
        return self.positioner.clamp_position(x, y)

    def _on_size_allocate(self, _widget: Gtk.Widget, alloc: Gdk.Rectangle) -> None:
        self.positioner.on_size_allocate(_widget, alloc)

    def _apply_initial_position(self) -> None:
        if self._cleaned_up:
            return
        self.positioner.apply_initial_position()

    def apply_top_bar_preset(self, preset: str) -> None:
        self.positioner.apply_top_bar_preset(preset)

    def reset_position(self) -> None:
        self.positioner.reset_position()

    # --- Top Bar Mode XInput2 Raw Pointer Handlers ---

    def _x11_to_logical(self, rx: int, ry: int) -> Tuple[int, int]:
        return self.positioner.x11_to_logical(rx, ry)

    def _hit_test_top_bar(self, lx: int, ly: int) -> bool:
        return self.positioner.hit_test_top_bar(lx, ly)

    def _set_raw_hover(self, hovering: bool) -> None:
        self.positioner.set_raw_hover(hovering)

    def _on_raw_button_press(self, button: int, rx: int, ry: int) -> None:
        self.positioner.on_raw_button_press(button, rx, ry)

    def _finish_raw_drag(self, button: int) -> None:
        self.positioner.finish_raw_drag(button)

    def _on_raw_motion(self, rx: int, ry: int, state: int) -> None:
        self.positioner.on_raw_motion(rx, ry, state)

    def _on_raw_button_release(self, button: int, _rx: int, _ry: int) -> None:
        self.positioner.on_raw_button_release(button, _rx, _ry)

    def _on_screensaver_changed(self, active: bool) -> None:
        GLib.idle_add(self._update_env_visibility)
        if not active:
            GLib.idle_add(self._on_workstation_unlocked)

    def _update_env_visibility(self) -> None:
        update_pill_env_visibility(self)

    def _on_button_press(self, _widget, event: Gdk.EventButton) -> bool:
        return self.positioner.on_button_press(_widget, event)

    def _on_motion(self, _widget, event: Gdk.EventMotion) -> bool:
        return self.positioner.on_motion(_widget, event)

    def _on_button_release(self, _widget, event: Gdk.EventButton) -> bool:
        return self.positioner.on_button_release(_widget, event)

    # --- Live 1-Second Interpolation & Tick ---

    def _current_local_for_ui(self) -> Optional[LocalTrackerSnapshot]:
        return resolve_local_for_ui(
            self.local_snapshot, self._last_poll_mono, self.simulate
        )

    def _check_notifications(
        self,
        daily: DailyTargetProgress,
        today_net: float,
        p_net: float,
        target_h: float,
        p_start: str,
    ) -> None:
        self.notifier.evaluate(
            self.config_service.config,
            daily,
            today_net,
            p_net,
            target_h,
            p_start,
            self._daily_done_at_str,
            lambda title, body, enabled: self.system_service.notify(
                title, body, enabled=enabled
            ),
        )

    # --- Pre-Lock Idle Flash ---

    @property
    def _idle_flashing(self) -> bool:
        return self.idle_coordinator.flashing

    @_idle_flashing.setter
    def _idle_flashing(self, val: bool) -> None:
        self.idle_coordinator.flashing = val

    def _preview_idle_overlay(
        self,
        color_hex: str,
        opacity: float,
        size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT,
        pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X,
        pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y,
    ) -> None:
        self.idle_coordinator.preview_overlay(
            color_hex, opacity, size_pct=size_pct, pos_x=pos_x, pos_y=pos_y
        )

    def _idle_flash_threshold_seconds(self) -> float:
        return self.idle_coordinator.threshold_seconds()

    def _get_effective_idle_seconds(self) -> Optional[float]:
        return self.idle_coordinator.effective_idle_seconds()

    def _should_idle_flash(self, locked_now: bool) -> bool:
        return self.idle_coordinator.should_flash(locked_now)

    def _apply_idle_flash_visuals(self) -> None:
        self.idle_coordinator.apply_visuals()

    def _start_idle_flash(self) -> None:
        self.idle_coordinator.start()

    def _stop_idle_flash(self) -> None:
        self.idle_coordinator.stop()

    def _on_idle_flash_step(self) -> bool:
        return self.idle_coordinator.step()

    def _on_user_activity(self) -> None:
        self.idle_coordinator.on_user_activity()

    def _on_tick(self) -> bool:
        return run_pill_tick(self)
