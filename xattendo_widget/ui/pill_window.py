"""Always-on-top draggable desktop pill widget and GNOME Top Bar overlay controller."""

import datetime
import math
import os
import sys
import time
from typing import Callable, Optional, Set, Tuple

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

from xattendo_widget.constants import (
    APP_NAME,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    DEFAULT_SOUND_PRESET,
    IDLE_FLASH_INTERVAL_MS,
    IDLE_SOUND_REPEAT_SECONDS,
    UPDATE_POLL_INTERVAL_SECONDS,
    UPDATE_UNLOCK_CHECK_COOLDOWN_SECONDS,
)
from xattendo_widget.core.calculator import (
    build_simulated_local_and_linked,
    calculate_daily_average_target,
    campus_now,
    campus_today,
    compute_effective_today_metrics,
    format_compact_hours,
    format_eta_clock,
    format_hms,
    is_date_skipped,
    merge_period_progress,
    resolve_period_bounds,
)
from xattendo_widget.i18n import is_rtl, tr
from xattendo_widget.models import DailyTargetProgress, LinkedAccountsState, LocalTrackerSnapshot, UserConfig
from xattendo_widget.services.account_linker import AccountLinker
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.desktop_entry import ensure_desktop_entry
from xattendo_widget.services.idle_monitor import IdleMonitor
from xattendo_widget.services.session_tracker import SessionTracker
from xattendo_widget.services.sound_service import SoundService
from xattendo_widget.services.system_service import SystemService
from xattendo_widget.services.update_service import UpdateInfo, UpdateService
from xattendo_widget.services.x11_topbar import (
    BUTTON1_MASK,
    BUTTON2_MASK,
    X11TopBarInputMonitor,
    is_x11_session,
)
from xattendo_widget.ui.history_window import HistoryWindow
from xattendo_widget.ui.idle_overlay import IdleFlashOverlay
from xattendo_widget.ui.onboarding_window import OnboardingWindow
from xattendo_widget.ui.popup_window import PopupWindow
from xattendo_widget.ui.ring_widget import ProgressRing
from xattendo_widget.ui.settings_window import SettingsPanel
from xattendo_widget.ui.styles import apply_rtl_layout, enable_rgba
from xattendo_widget.ui.web_login_window import WebLoginWindow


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
        self._top_bar_mode = bool(config_service.config.top_bar_mode) and is_x11_session()
        win_type = Gtk.WindowType.POPUP if self._top_bar_mode else Gtk.WindowType.TOPLEVEL
        super().__init__(type=win_type)

        self.config_service = config_service
        self.session_tracker = session_tracker
        self.account_linker = account_linker
        self.system_service = system_service
        self.update_service = update_service or UpdateService()
        self.sound_service = sound_service or SoundService()
        self.simulate = simulate
        self.on_top_bar_mode_changed = on_top_bar_mode_changed

        self._tick_source_id: Optional[int] = None
        self._sync_source_id: Optional[int] = None
        self._onboarding_timer_id: Optional[int] = None
        self._update_check_source_id: Optional[int] = None
        self._x11_monitor: Optional[X11TopBarInputMonitor] = None
        self._idle_monitor = idle_monitor or IdleMonitor()
        self._idle_flashing: bool = False
        self._idle_flash_phase: bool = False
        self._flash_source_id: Optional[int] = None
        self._last_idle_sound_mono: float = 0.0
        self._ring_base_fraction: float = 0.0
        self._ring_base_state: str = 'active'
        self.idle_overlay = IdleFlashOverlay()
        self._pending_update: Optional[UpdateInfo] = None
        self._notified_update_ver: str = ''
        self._hidden_by_env = False
        self._syncing = False
        self._sync_gen: int = 0

        self.local_snapshot: Optional[LocalTrackerSnapshot] = None
        self.linked_state: Optional[LinkedAccountsState] = initial_linked
        self.triggered_events: Set[str] = set(initial_triggered_events) if initial_triggered_events else set()
        self._last_poll_mono: float = 0.0
        self._last_update_check_mono: Optional[float] = None
        self._last_campus_day: datetime.date = campus_today()
        self._daily_done_at_str: Optional[str] = None
        self._was_daily_done: Optional[bool] = None

        self._pos_x: int = 0
        self._pos_y: int = 0

        # Floating-mode GTK drag state
        self._dragging = False
        self._drag_moved = False
        self._drag_start_x = 0.0
        self._drag_start_y = 0.0
        self._win_start_x = 0
        self._win_start_y = 0

        # Top-bar XInput2 raw interaction state
        self._raw_dragging = False
        self._raw_drag_button = 0
        self._raw_drag_moved = False
        self._raw_drag_start_x = 0
        self._raw_drag_start_y = 0
        self._raw_win_start_x = 0
        self._raw_hovered = False

        self.get_style_context().add_class('xattendo-transparent')
        self.set_title(APP_NAME)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_resizable(False)
        self.stick()
        enable_rgba(self)

        event_box = Gtk.EventBox()
        event_box.set_visible_window(False)
        if not self._top_bar_mode:
            event_box.add_events(
                Gdk.EventMask.BUTTON_PRESS_MASK
                | Gdk.EventMask.BUTTON_RELEASE_MASK
                | Gdk.EventMask.POINTER_MOTION_MASK
            )
            event_box.connect('button-press-event', self._on_button_press)
            event_box.connect('button-release-event', self._on_button_release)
            event_box.connect('motion-notify-event', self._on_motion)

        spacing = 6 if self._top_bar_mode else 8
        self.pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
        self.pill.get_style_context().add_class('xattendo-pill')
        if self._top_bar_mode:
            self.pill.get_style_context().add_class('top-bar-mode')
        event_box.add(self.pill)
        self.add(event_box)

        ring_size = 16 if self._top_bar_mode else 18
        self.ring_widget = ProgressRing(size=ring_size)
        self.ring_widget.set_valign(Gtk.Align.CENTER)
        self.pill.pack_start(self.ring_widget, False, False, 0)

        self.name_lbl = Gtk.Label(label=tr(self.config_service.config.language, 'pill_done'))
        self.name_lbl.get_style_context().add_class('xattendo-pill-name')
        self.name_lbl.set_no_show_all(True)
        self.pill.pack_start(self.name_lbl, False, False, 0)

        self.sep_lbl = Gtk.Label(label='|')
        self.sep_lbl.get_style_context().add_class('xattendo-pill-sep')
        self.sep_lbl.set_no_show_all(True)
        self.pill.pack_start(self.sep_lbl, False, False, 0)

        self.time_lbl = Gtk.Label(label='00:00:00')
        self.time_lbl.set_direction(Gtk.TextDirection.LTR)
        self.time_lbl.get_style_context().add_class('xattendo-pill-time')
        self.pill.pack_start(self.time_lbl, False, False, 0)

        self.eta_lbl = Gtk.Label(label='')
        self.eta_lbl.set_direction(Gtk.TextDirection.LTR)
        self.eta_lbl.get_style_context().add_class('xattendo-pill-eta')
        self.eta_lbl.set_no_show_all(True)
        self.pill.pack_start(self.eta_lbl, False, False, 0)

        self.web_login_win = WebLoginWindow(
            config_service=self.config_service,
            on_credentials_captured=self._on_web_credentials_captured,
            on_open_external=self.system_service.open_url,
        )
        self.onboarding_win = OnboardingWindow(
            config_service=self.config_service,
            on_open_web_login=self.web_login_win.open_login,
        )
        self.settings_panel = SettingsPanel(
            config_service=self.config_service,
            update_service=self.update_service,
            on_reset_position=self.reset_position,
            on_sync_accounts=self._on_manual_refresh,
            on_open_url=self.system_service.open_url,
            on_top_bar_mode_changed=self._handle_top_bar_mode_changed,
            on_top_bar_preset=self.apply_top_bar_preset,
            on_reload_app=self.reload_app,
            on_quit_app=self.quit_app,
            on_open_web_login=self.web_login_win.open_login,
            is_child_modal_open=self.web_login_win.get_visible,
            on_open_guide=lambda: self.onboarding_win.open_guide(0),
            on_clear_cookies_and_sync=self.clear_cookies_and_sync,
            on_preview_idle_overlay=self._preview_idle_overlay,
            on_test_sound=lambda vol, preset=DEFAULT_SOUND_PRESET: self.sound_service.play_preview(vol, kind=preset),
        )
        self.settings_win = self.settings_panel
        self.history_win = HistoryWindow(
            config_service=self.config_service,
            on_refresh=self._on_manual_refresh,
        )
        self.popup_win = PopupWindow(
            config_service=self.config_service,
            on_open_settings=lambda: self.popup_win.open_near(
                self, self._current_local_for_ui(), self.linked_state, page='settings'
            ),
            on_open_history=lambda: self.history_win.open_window(self._current_local_for_ui(), self.linked_state),
            on_open_url=self.system_service.open_url,
            on_refresh=self._on_manual_refresh,
            on_reload=self.reload_app,
            on_quit=self.quit_app,
            on_open_web_login=self.web_login_win.open_login,
            update_service=self.update_service,
            on_restart_after_update=self.restart_after_update,
            settings_panel=self.settings_panel,
        )

        self.connect('size-allocate', self._on_size_allocate)
        self.config_service.subscribe(self._on_config_changed)

        if self._top_bar_mode:
            self._x11_monitor = X11TopBarInputMonitor(
                on_button_press=self._on_raw_button_press,
                on_button_release=self._on_raw_button_release,
                on_motion=self._on_raw_motion,
                on_screensaver_changed=self._on_screensaver_changed,
                on_activity=self._on_user_activity,
            )
            if not self._x11_monitor.start():
                self._x11_monitor = None
                self.config_service.config.top_bar_mode = False
                self.config_service.save(notify=False)
                if self.on_top_bar_mode_changed:
                    GLib.idle_add(self.on_top_bar_mode_changed, False)

        self.show_all()
        apply_rtl_layout(
            self,
            is_rtl(self.config_service.config.language),
            ltr_widgets=(self.time_lbl, self.eta_lbl),
        )
        GLib.idle_add(self._apply_initial_position)

        if self.simulate:
            self.local_snapshot, self.linked_state = build_simulated_local_and_linked(self.simulate)
        else:
            self.local_snapshot = self.session_tracker.poll(
                closing=False,
                period_bounds=self._resolved_period_bounds(),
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
        elif self.simulate == 'update':
            sim_info = UpdateInfo(
                version='9.9.9',
                download_url='simulate://update',
                notes='• Universal browser login\n• Crisp vector icons\n• Daily goal finish ETA',
                mandatory=True,
            )
            GLib.idle_add(self._apply_pending_update, sim_info)

        if not self.simulate and not self.config_service.config.onboarding_completed:
            self._onboarding_timer_id = GLib.timeout_add(500, self._maybe_show_onboarding)

    def _maybe_show_onboarding(self) -> bool:
        self._onboarding_timer_id = None
        if not self.config_service.config.onboarding_completed:
            self.onboarding_win.open_guide(0)
        return False

    def cleanup(self) -> None:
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

    def _on_web_credentials_captured(self, _attendo_token: str, _intra_cookie: str) -> None:
        self.settings_win.sync_captured_credentials()
        self.sync_accounts(force=True)

    def clear_cookies_and_sync(self) -> None:
        cfg = self.config_service.config
        cfg.attendo_token = ''
        cfg.intra_cookie = ''
        cfg.cached_period_start = ''
        cfg.cached_period_end = ''
        self.config_service.save(notify=False)
        self.settings_win.sync_captured_credentials()
        self.web_login_win.clear_cookies(on_done=lambda: self.sync_accounts(force=True))

    def _schedule_account_sync(self) -> None:
        if self._sync_source_id is not None:
            GLib.source_remove(self._sync_source_id)
            self._sync_source_id = None
        if not self.simulate:
            interval = max(30, self.config_service.config.refresh_interval_seconds)
            self._sync_source_id = GLib.timeout_add_seconds(interval, self._on_sync_timer)

    def _on_sync_timer(self) -> bool:
        self.sync_accounts()
        return True

    def _resolved_period_bounds(self) -> Tuple[datetime.date, datetime.date]:
        cfg = self.config_service.config
        return resolve_period_bounds(
            linked=self.linked_state,
            period_start_weekday=cfg.period_start_weekday,
            cached_period_start=cfg.cached_period_start,
            cached_period_end=cfg.cached_period_end,
        )

    def sync_accounts(self, force: bool = False) -> None:
        if self.simulate or (self._syncing and not force):
            return
        self._syncing = True
        self._sync_gen += 1
        gen = self._sync_gen
        cfg = self.config_service.config

        def on_done(state: LinkedAccountsState) -> None:
            GLib.idle_add(self._on_accounts_synced, state, gen)

        self.account_linker.sync_async(
            browser_pref=cfg.browser_preference,
            intra_login=cfg.intra_login,
            attendo_token=cfg.attendo_token,
            intra_cookie=cfg.intra_cookie,
            on_result=on_done,
            period_start_weekday=cfg.period_start_weekday,
            cached_period_start=cfg.cached_period_start,
            cached_period_end=cfg.cached_period_end,
        )

    def _on_accounts_synced(self, state: LinkedAccountsState, gen: Optional[int] = None) -> bool:
        if gen is not None and gen != self._sync_gen:
            return False
        self._syncing = False
        self.linked_state = state
        if state.attendo_linked and state.current_period is not None:
            cp = state.current_period
            s_str = (cp.start or '')[:10]
            e_str = (cp.end or '')[:10]
            if len(s_str) == 10 and len(e_str) == 10:
                try:
                    datetime.date.fromisoformat(s_str)
                    datetime.date.fromisoformat(e_str)
                    cfg = self.config_service.config
                    if cfg.cached_period_start != s_str or cfg.cached_period_end != e_str:
                        cfg.cached_period_start = s_str
                        cfg.cached_period_end = e_str
                        self.config_service.save(notify=False)
                except ValueError:
                    pass
        if not self.simulate:
            try:
                self.local_snapshot = self.session_tracker.poll(
                    closing=False,
                    period_bounds=self._resolved_period_bounds(),
                )
                self._last_poll_mono = time.monotonic()
            except Exception:
                pass
        self.settings_win.update_linked_status(state)
        self._on_tick()
        return False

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
        if self.simulate or not self.update_service.is_configured:
            return
        self._last_update_check_mono = time.monotonic()
        self.update_service.check_async(self._on_startup_update_check)

    def _maybe_check_updates(self, min_interval: float) -> None:
        if self.simulate or not self.update_service.is_configured:
            return
        now_mono = time.monotonic()
        if self._last_update_check_mono is not None and (now_mono - self._last_update_check_mono) < min_interval:
            return
        self._trigger_update_check()

    def _on_manual_refresh(self) -> None:
        self.sync_accounts(force=True)
        self._maybe_check_updates(15.0)

    def _on_workstation_unlocked(self) -> bool:
        self._maybe_check_updates(UPDATE_UNLOCK_CHECK_COOLDOWN_SECONDS)
        return False

    def _on_periodic_update_check(self) -> bool:
        self._trigger_update_check()
        return True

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
        if remote_version and download_url:
            info = self.update_service.latest_info or UpdateInfo(
                version=remote_version,
                download_url=download_url,
                mandatory=True,
            )
            GLib.idle_add(self._apply_pending_update, info)

    def _apply_pending_update(self, info: UpdateInfo) -> bool:
        self._pending_update = info
        self.popup_win.set_pending_update(info)
        self.settings_win.set_available_update(info.version, info.download_url)

        if self._notified_update_ver != info.version:
            self._notified_update_ver = info.version
            lang = self.config_service.config.language
            if info.mandatory:
                self.system_service.notify(
                    tr(lang, 'notif_force_update_title'),
                    tr(lang, 'notif_force_update_body', version=info.version),
                    self.config_service.config.notifications_enabled,
                )
                if not self.simulate and not self.popup_win.get_visible():
                    self.history_win.hide()
                    self.onboarding_win.hide()
                    self.popup_win.toggle_near(self, self._current_local_for_ui(), self.linked_state)
            else:
                self.system_service.notify(
                    tr(lang, 'notif_update_title'),
                    tr(lang, 'notif_update_body', version=info.version),
                    self.config_service.config.notifications_enabled,
                )

        self._on_tick()
        return False

    def _on_config_changed(self, cfg: UserConfig) -> None:
        if not cfg.idle_flash_enabled:
            self._stop_idle_flash()
        elif self._idle_flashing:
            self._apply_idle_flash_visuals()
        if cfg.position_locked:
            self._raw_dragging = False
            self._raw_drag_button = 0
            self._dragging = False
        apply_rtl_layout(self, is_rtl(cfg.language), ltr_widgets=(self.time_lbl, self.eta_lbl))
        self.onboarding_win.apply_language(cfg.language)
        self.web_login_win.apply_language(cfg.language)
        self.popup_win.apply_language(cfg.language)
        self.history_win.apply_language(cfg.language)
        if not self.simulate:
            try:
                self.local_snapshot = self.session_tracker.poll(
                    closing=False,
                    period_bounds=self._resolved_period_bounds(),
                )
                self._last_poll_mono = time.monotonic()
            except Exception:
                pass
        self._schedule_account_sync()
        self._on_tick()

    def _get_monitor_metrics(self) -> Tuple[Gdk.Rectangle, int]:
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geo = monitor.get_geometry()
        wa = monitor.get_workarea()
        raw_panel_h = wa.y - geo.y
        panel_h = raw_panel_h if 16 <= raw_panel_h <= 64 else 28
        return (geo, panel_h)

    def _top_bar_y(self) -> int:
        geo, panel_h = self._get_monitor_metrics()
        _, height = self.get_size()
        return geo.y + max(0, (panel_h - height) // 2)

    def _move_to(self, x: int, y: int) -> None:
        self._pos_x = x
        self._pos_y = y
        self.move(x, y)

    def get_screen_rect(self) -> Tuple[int, int, int, int]:
        width, height = self.get_size()
        if self._top_bar_mode:
            return (self._pos_x, self._pos_y, width, height)
        px, py = self.get_position()
        return (px, py, width, height)

    def _clamp_position(self, x: int, y: int) -> Tuple[int, int]:
        geo, panel_h = self._get_monitor_metrics()
        width, height = self.get_size()
        min_x = geo.x + 4
        max_x = geo.x + geo.width - max(width, 120) - 4
        if self._top_bar_mode:
            return (max(min_x, min(x, max_x)), self._top_bar_y())
        min_y = geo.y + panel_h
        max_y = geo.y + geo.height - max(height, 30) - 4
        return (max(min_x, min(x, max_x)), max(min_y, min(y, max_y)))

    def _on_size_allocate(self, _widget, _allocation) -> None:
        if not self._top_bar_mode or self._hidden_by_env:
            return
        nx, ny = self._clamp_position(self._pos_x, self._top_bar_y())
        if nx != self._pos_x or ny != self._pos_y:
            self._move_to(nx, ny)

    def _apply_initial_position(self) -> bool:
        cfg = self.config_service.config
        if self._top_bar_mode:
            if isinstance(cfg.top_bar_x, int):
                cx, cy = self._clamp_position(cfg.top_bar_x, self._top_bar_y())
                self._move_to(cx, cy)
                if cx != cfg.top_bar_x:
                    cfg.top_bar_x = cx
                    self.config_service.save(notify=False)
            else:
                self.reset_position()
            self._update_env_visibility()
            return False

        if isinstance(cfg.widget_x, int) and isinstance(cfg.widget_y, int):
            cx, cy = self._clamp_position(cfg.widget_x, cfg.widget_y)
            self._move_to(cx, cy)
            if cx != cfg.widget_x or cy != cfg.widget_y:
                cfg.widget_x, cfg.widget_y = cx, cy
                self.config_service.save(notify=False)
        else:
            self.reset_position()
        return False

    def apply_top_bar_preset(self, preset: str) -> None:
        geo, _ = self._get_monitor_metrics()
        if preset == 'left':
            target_x = geo.x + int(geo.width * 0.28)
        elif preset == 'center_right':
            target_x = geo.x + int(geo.width * 0.62)
        else:
            target_x = geo.x + int(geo.width * 0.74)

        if self._top_bar_mode:
            nx, ny = self._clamp_position(target_x, self._top_bar_y())
            self._move_to(nx, ny)
            self.config_service.config.top_bar_x = nx
        else:
            self.config_service.config.top_bar_x = target_x
        self.config_service.save(notify=False)
        if self.popup_win.get_visible():
            GLib.idle_add(self.popup_win._reposition_near_anchor)

    def reset_position(self) -> None:
        if self._top_bar_mode:
            self.apply_top_bar_preset('right')
            return
        geo, panel_h = self._get_monitor_metrics()
        x = geo.x + geo.width - 190
        y = geo.y + panel_h + 4
        x, y = self._clamp_position(x, y)
        self._move_to(x, y)
        self.config_service.config.widget_x = x
        self.config_service.config.widget_y = y
        self.config_service.save(notify=False)
        if self.popup_win.get_visible():
            GLib.idle_add(self.popup_win._reposition_near_anchor)

    # --- Top Bar Mode XInput2 Raw Pointer Handlers ---

    def _x11_to_logical(self, rx_px: int, ry_px: int) -> Tuple[int, int]:
        scale = max(1, self.get_scale_factor())
        return (rx_px // scale, ry_px // scale)

    def _hit_test_top_bar(self, lx: int, ly: int) -> bool:
        if self._hidden_by_env or not self.get_visible():
            return False
        geo, panel_h = self._get_monitor_metrics()
        px, py, pw, ph = self.get_screen_rect()
        top_edge = min(py, geo.y)
        bottom_edge = max(py + ph, geo.y + panel_h)
        return (px <= lx <= px + pw) and (top_edge <= ly <= bottom_edge)

    def _set_raw_hover(self, hovered: bool) -> None:
        if hovered == self._raw_hovered:
            return
        self._raw_hovered = hovered
        ctx = self.pill.get_style_context()
        if hovered:
            ctx.add_class('xattendo-pill-hover')
        else:
            ctx.remove_class('xattendo-pill-hover')

    def _on_raw_button_press(self, button: int, rx_px: int, ry_px: int) -> None:
        lx, ly = self._x11_to_logical(rx_px, ry_px)
        if self.popup_win.get_visible():
            if (
                self.popup_win.allows_outside_dismiss
                and not self.settings_panel.is_modal_open
                and (time.monotonic() - self.popup_win._opened_at) >= 0.20
                and not self.popup_win.contains_screen_point(lx, ly)
                and not self._hit_test_top_bar(lx, ly)
            ):
                self.popup_win.hide()
                return
        if not self._hit_test_top_bar(lx, ly):
            return
        if button == 2 and self.config_service.config.position_locked:
            return
        if button in (1, 2):
            self._raw_dragging = True
            self._raw_drag_button = button
            self._raw_drag_moved = False
            self._raw_drag_start_x = lx
            self._raw_drag_start_y = ly
            self._raw_win_start_x = self._pos_x
        elif button == 3:
            if self.popup_win.is_force_update_active:
                if not self.popup_win.get_visible():
                    self.popup_win.toggle_near(self, self._current_local_for_ui(), self.linked_state)
                return
            self.history_win.hide()
            self.popup_win.open_near(self, self._current_local_for_ui(), self.linked_state, page='settings')

    def _finish_raw_drag(self, button: int) -> None:
        was_moved = self._raw_drag_moved
        self._raw_dragging = False
        self._raw_drag_button = 0
        self._raw_drag_moved = False
        if was_moved:
            self.config_service.config.top_bar_x = self._pos_x
            self.config_service.save(notify=False)
        elif button == 1:
            self.popup_win.toggle_near(self, self._current_local_for_ui(), self.linked_state)

    def _on_raw_motion(self, rx_px: int, ry_px: int, mask: int) -> None:
        lx, ly = self._x11_to_logical(rx_px, ry_px)
        self._set_raw_hover(self._hit_test_top_bar(lx, ly))
        if not self._raw_dragging:
            return
        expected_mask = BUTTON1_MASK if self._raw_drag_button == 1 else BUTTON2_MASK
        if (mask & expected_mask) == 0:
            self._finish_raw_drag(self._raw_drag_button)
            return
        if self.config_service.config.position_locked:
            return
        dx = lx - self._raw_drag_start_x
        if abs(dx) > 6:
            self._raw_drag_moved = True
            if self.popup_win.get_visible():
                self.popup_win.hide()
            nx, ny = self._clamp_position(self._raw_win_start_x + dx, self._top_bar_y())
            self._move_to(nx, ny)

    def _on_raw_button_release(self, button: int, _rx_px: int, _ry_px: int) -> None:
        if not self._raw_dragging or button != self._raw_drag_button:
            return
        self._finish_raw_drag(button)

    def _on_screensaver_changed(self, active: bool) -> None:
        GLib.idle_add(self._update_env_visibility)
        if not active:
            GLib.idle_add(self._on_workstation_unlocked)

    def _update_env_visibility(self) -> bool:
        if not self._top_bar_mode or not self._x11_monitor:
            return False
        screensaver_active = self._x11_monitor.screensaver_active
        fullscreen_active = self._x11_monitor.is_fullscreen_active()
        should_hide = screensaver_active or fullscreen_active
        if should_hide and not self._hidden_by_env:
            self._hidden_by_env = True
            if screensaver_active or not self.config_service.config.idle_overlay_enabled:
                self._stop_idle_flash()
            self._raw_dragging = False
            self._set_raw_hover(False)
            self.popup_win.hide()
            self.hide()
        elif not should_hide and self._hidden_by_env:
            self._hidden_by_env = False
            self.show_all()
            nx, ny = self._clamp_position(self._pos_x, self._top_bar_y())
            self._move_to(nx, ny)
        return False

    # --- Floating Mode GTK Pointer Handlers ---

    def _on_button_press(self, _widget, event) -> bool:
        self._on_user_activity()
        if event.button == 1:
            self._dragging = True
            self._drag_moved = False
            self._drag_start_x = event.x_root
            self._drag_start_y = event.y_root
            self._win_start_x, self._win_start_y = self.get_position()
            return True
        if event.button == 3:
            if self.popup_win.is_force_update_active:
                if not self.popup_win.get_visible():
                    self.popup_win.toggle_near(self, self._current_local_for_ui(), self.linked_state)
                return True
            self.history_win.hide()
            self.popup_win.open_near(self, self._current_local_for_ui(), self.linked_state, page='settings')
            return True
        return False

    def _on_motion(self, _widget, event) -> bool:
        self._on_user_activity()
        if not self._dragging or self.config_service.config.position_locked:
            return False
        dx = int(event.x_root - self._drag_start_x)
        dy = int(event.y_root - self._drag_start_y)
        if abs(dx) > 4 or abs(dy) > 4:
            self._drag_moved = True
            if self.popup_win.get_visible():
                self.popup_win.hide()
            nx, ny = self._clamp_position(self._win_start_x + dx, self._win_start_y + dy)
            self._move_to(nx, ny)
        return True

    def _on_button_release(self, _widget, event) -> bool:
        if event.button == 1 and self._dragging:
            self._dragging = False
            if self._drag_moved:
                x, y = self.get_position()
                self._pos_x, self._pos_y = x, y
                self.config_service.config.widget_x = x
                self.config_service.config.widget_y = y
                self.config_service.save(notify=False)
            else:
                self.popup_win.toggle_near(self, self._current_local_for_ui(), self.linked_state)
            return True
        return False

    # --- Live 1-Second Interpolation & Tick ---

    def _current_local_for_ui(self) -> Optional[LocalTrackerSnapshot]:
        base = self.local_snapshot
        if base is None:
            return None
        cur = base.current_session
        if cur is None or not cur.live:
            return base

        elapsed = max(0.0, time.time() - base.now_ts)
        if elapsed < 0.25:
            return base

        add_net = 0.0 if cur.locked_now else elapsed
        add_lock = elapsed if cur.locked_now else 0.0
        new_cur = type(cur)(
            host=cur.host,
            session_id=cur.session_id,
            start_ts=cur.start_ts,
            end_ts=cur.end_ts + elapsed,
            live=cur.live,
            locked_now=cur.locked_now,
            gross_sec=cur.gross_sec + elapsed,
            locked_sec=cur.locked_sec + add_lock,
            net_sec=cur.net_sec + add_net,
            lock_count=cur.lock_count,
            intervals=cur.intervals,
        )

        def _bump(wt):
            return type(wt)(
                net_seconds=wt.net_seconds + add_net,
                locked_seconds=wt.locked_seconds + add_lock,
                gross_seconds=wt.gross_seconds + elapsed,
                sessions=wt.sessions,
            )

        return LocalTrackerSnapshot(
            now_ts=base.now_ts + elapsed,
            current_session=new_cur,
            today=_bump(base.today),
            period_start=base.period_start,
            period_end=base.period_end,
            period=_bump(base.period),
            week=_bump(base.week),
            month=_bump(base.month),
            today_locks=base.today_locks,
            recent_sessions=base.recent_sessions,
        )

    def _check_notifications(
        self,
        daily: DailyTargetProgress,
        today_net: float,
        p_net: float,
        target_h: float,
        p_start: str,
    ) -> None:
        cfg = self.config_service.config
        lang = cfg.language
        today_iso = campus_today().isoformat()

        if not daily.is_off_day and daily.daily_target_seconds > 0:
            daily_target_str = format_compact_hours(daily.daily_target_seconds)
            if daily.done and cfg.goal_reached_notify:
                key = f'{today_iso}-daily-done'
                if key not in self.triggered_events:
                    self.triggered_events.add(key)
                    if self._daily_done_at_str:
                        body = tr(
                            lang,
                            'notif_daily_done_body_at',
                            target=daily_target_str,
                            time=self._daily_done_at_str,
                            logged=format_compact_hours(today_net),
                        )
                    else:
                        body = tr(
                            lang,
                            'notif_daily_done_body',
                            target=daily_target_str,
                            logged=format_compact_hours(today_net),
                        )
                    self.system_service.notify(
                        tr(lang, 'notif_daily_done_title'),
                        body,
                        enabled=cfg.notifications_enabled,
                    )
            elif not daily.done and cfg.almost_goal_enabled:
                rem_daily_min = math.ceil(daily.remaining_today_seconds / 60.0)
                if 0 < rem_daily_min <= cfg.almost_goal_minutes:
                    key = f'{today_iso}-daily-almost'
                    if key not in self.triggered_events:
                        self.triggered_events.add(key)
                        self.system_service.notify(
                            tr(lang, 'notif_daily_almost_title'),
                            tr(lang, 'notif_daily_almost_body', minutes=rem_daily_min, target=daily_target_str),
                            enabled=cfg.notifications_enabled,
                        )

        rem_min = math.ceil(max(0.0, target_h * 3600.0 - p_net) / 60.0)
        goal_str = format_compact_hours(target_h * 3600.0)
        period_key = p_start or today_iso

        if rem_min == 0 and cfg.goal_reached_notify:
            key = f'{period_key}-goal-reached'
            if key not in self.triggered_events:
                self.triggered_events.add(key)
                self.system_service.notify(
                    tr(lang, 'notif_goal_title'),
                    tr(lang, 'notif_goal_body', goal=goal_str, logged=format_compact_hours(p_net)),
                    enabled=cfg.notifications_enabled,
                )

    # --- Pre-Lock Idle Flash ---

    def _preview_idle_overlay(
        self,
        color_hex: str,
        opacity: float,
        size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT,
        pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X,
        pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y,
    ) -> None:
        self.idle_overlay.preview(color_hex, opacity, size_pct=size_pct, pos_x=pos_x, pos_y=pos_y)

    def _idle_flash_threshold_seconds(self) -> float:
        return float(self.config_service.config.idle_flash_seconds)

    def _get_effective_idle_seconds(self) -> Optional[float]:
        if self.simulate == 'idle':
            return self._idle_flash_threshold_seconds() + 5.0
        if self.simulate is not None:
            return 0.0
        return self._idle_monitor.get_idle_seconds()

    def _should_idle_flash(self, locked_now: bool) -> bool:
        cfg = self.config_service.config
        if not cfg.idle_flash_enabled or locked_now:
            return False
        if self.simulate != 'idle' and cfg.silence_idle_on_off_days and is_date_skipped(
            campus_today(),
            cfg.off_weekdays,
            cfg.skipped_dates,
            cfg.unskipped_dates,
        ):
            return False
        if self._x11_monitor is not None and self._x11_monitor.screensaver_active:
            return False
        if self._hidden_by_env and not cfg.idle_overlay_enabled:
            return False
        idle_sec = self._get_effective_idle_seconds()
        return idle_sec is not None and idle_sec >= self._idle_flash_threshold_seconds()

    def _apply_idle_flash_visuals(self) -> None:
        ctx = self.pill.get_style_context()
        cfg = self.config_service.config
        if not self._idle_flashing:
            ctx.remove_class('idle-warning')
            ctx.remove_class('idle-flash-on')
            self.ring_widget.set_state(self._ring_base_fraction, self._ring_base_state)
            self.idle_overlay.hide_flash()
            return
        ctx.add_class('idle-warning')
        if self._idle_flash_phase:
            ctx.add_class('idle-flash-on')
            self.ring_widget.set_state(self._ring_base_fraction, 'alert_bright')
        else:
            ctx.remove_class('idle-flash-on')
            self.ring_widget.set_state(self._ring_base_fraction, 'alert')

        if cfg.idle_overlay_enabled:
            self.idle_overlay.show_flash(
                cfg.idle_overlay_color,
                cfg.idle_overlay_opacity,
                self._idle_flash_phase,
                size_pct=cfg.idle_overlay_size_pct,
                pos_x=cfg.idle_overlay_pos_x,
                pos_y=cfg.idle_overlay_pos_y,
            )
        else:
            self.idle_overlay.hide_flash()

    def _maybe_play_idle_sound(self) -> None:
        if self.simulate == 'idle':
            return
        cfg = self.config_service.config
        if not cfg.sound_enabled:
            return
        now_mono = time.monotonic()
        if (now_mono - self._last_idle_sound_mono) >= IDLE_SOUND_REPEAT_SECONDS:
            if self.sound_service.play_alert(cfg.sound_enabled, cfg.sound_volume, kind=cfg.sound_preset):
                self._last_idle_sound_mono = now_mono

    def _start_idle_flash(self) -> None:
        if self._idle_flashing:
            return
        self._idle_flashing = True
        self._idle_flash_phase = True
        self._apply_idle_flash_visuals()
        self._maybe_play_idle_sound()
        if self._flash_source_id is None:
            self._flash_source_id = GLib.timeout_add(IDLE_FLASH_INTERVAL_MS, self._on_idle_flash_step)

    def _stop_idle_flash(self) -> None:
        if self._flash_source_id is not None:
            GLib.source_remove(self._flash_source_id)
            self._flash_source_id = None
        if not self._idle_flashing:
            return
        self._idle_flashing = False
        self._idle_flash_phase = False
        self._last_idle_sound_mono = 0.0
        self._apply_idle_flash_visuals()

    def _on_idle_flash_step(self) -> bool:
        if not self._idle_flashing:
            self._flash_source_id = None
            return False
        local = self._current_local_for_ui()
        locked_now = bool(local and local.current_session and local.current_session.locked_now)
        if not self._should_idle_flash(locked_now):
            self._flash_source_id = None
            self._stop_idle_flash()
            return False
        self._idle_flash_phase = not self._idle_flash_phase
        self._apply_idle_flash_visuals()
        self._maybe_play_idle_sound()
        return True

    def _on_user_activity(self) -> None:
        self._idle_monitor.record_activity()
        if self._idle_flashing and self.simulate != 'idle':
            self._stop_idle_flash()

    def _on_tick(self) -> bool:
        if self._top_bar_mode:
            self._update_env_visibility()
            if self._raw_dragging and self._x11_monitor:
                ptr = self._x11_monitor.query_pointer()
                if ptr is not None:
                    expected_mask = BUTTON1_MASK if self._raw_drag_button == 1 else BUTTON2_MASK
                    if (ptr[2] & expected_mask) == 0:
                        self._finish_raw_drag(self._raw_drag_button)

        now_mono = time.monotonic()
        if not self.simulate and (now_mono - self._last_poll_mono) >= 2.0:
            self._last_poll_mono = now_mono
            try:
                self.local_snapshot = self.session_tracker.poll(
                    closing=False,
                    period_bounds=self._resolved_period_bounds(),
                )
            except Exception:
                pass

        today = campus_today()
        if today != self._last_campus_day:
            self._last_campus_day = today
            self._daily_done_at_str = None
            self._was_daily_done = None
            self.triggered_events.clear()
            self.sync_accounts()

        local = self._current_local_for_ui()
        if local is None:
            return True

        cfg = self.config_service.config
        lang = cfg.language
        today_net, _today_gross, _today_locked = compute_effective_today_metrics(local, self.linked_state)
        daily = calculate_daily_average_target(
            local,
            self.linked_state,
            today_net,
            fallback_target_hours=cfg.period_target_hours,
            manual_daily_target_enabled=cfg.manual_daily_target_enabled,
            manual_daily_target_minutes=cfg.manual_daily_target_minutes,
            off_weekdays=cfg.off_weekdays,
            skipped_dates=cfg.skipped_dates,
            manual_daily_targets=cfg.manual_daily_targets,
            skip_off_days_in_period=True,
            date_daily_targets=cfg.date_daily_targets,
            unskipped_dates=cfg.unskipped_dates,
        )
        p_net, target_h, p_start, _p_end, pct, _left_h = merge_period_progress(
            local.period.net_seconds,
            today_net,
            self.linked_state,
            fallback_target_hours=cfg.period_target_hours,
            default_start=local.period_start,
            default_end=local.period_end,
        )

        ctx = self.pill.get_style_context()
        ctx.remove_class('goal-reached')
        ctx.remove_class('locked-mode')
        ctx.remove_class('off-day-mode')
        ctx.remove_class('update-required')

        locked_now = bool(local.current_session and local.current_session.locked_now)

        if daily.is_off_day:
            self._ring_base_fraction = 1.0
            self._ring_base_state = 'off'
            ctx.add_class('off-day-mode')
            self.ring_widget.set_state(1.0, 'off')
            self.name_lbl.set_text(tr(lang, 'pill_off'))
            self.name_lbl.show()
            self.sep_lbl.show()
        elif daily.done:
            self._ring_base_fraction = 1.0
            self._ring_base_state = 'done'
            ctx.add_class('goal-reached')
            self.ring_widget.set_state(1.0, 'done')
            self.name_lbl.set_text(tr(lang, 'pill_done'))
            self.name_lbl.show()
            self.sep_lbl.show()
        elif locked_now:
            self._ring_base_fraction = daily.fraction
            self._ring_base_state = 'locked'
            ctx.add_class('locked-mode')
            self.ring_widget.set_state(daily.fraction, 'locked')
            self.name_lbl.set_text(tr(lang, 'pill_locked'))
            self.name_lbl.show()
            self.sep_lbl.show()
        else:
            self._ring_base_fraction = daily.fraction
            self._ring_base_state = 'active'
            self.ring_widget.set_state(daily.fraction, 'active')
            self.name_lbl.hide()
            self.sep_lbl.hide()

        if cfg.pill_display_mode == 'hours':
            self.time_lbl.set_text(format_compact_hours(today_net))
        elif cfg.pill_display_mode == 'period_pct':
            self.time_lbl.set_text(f'{pct:.0f}%')
        else:
            self.time_lbl.set_text(format_hms(today_net))

        # Track live daily-goal completion timestamp and display finish time on pill
        if not daily.is_off_day and self._was_daily_done is False and daily.done:
            self._daily_done_at_str = campus_now().strftime('%H:%M')
        elif not daily.done or daily.is_off_day:
            self._daily_done_at_str = None
        self._was_daily_done = daily.done if not daily.is_off_day else None

        if self._pending_update is not None:
            ctx.add_class('update-required')
            ver_clean = self._pending_update.version.lstrip('vV')
            self.eta_lbl.set_text(tr(lang, 'pill_update_badge', version=f'v{ver_clean}'))
            self.eta_lbl.show()
            self.pill.set_tooltip_text(tr(lang, 'notif_force_update_body', version=f'v{ver_clean}'))
        elif daily.is_off_day:
            self.eta_lbl.hide()
            self.pill.set_tooltip_text(tr(lang, 'pace_off_day_text'))
        elif cfg.show_pill_eta and not daily.done and not locked_now and daily.daily_target_seconds > 0:
            eta_str = format_eta_clock(local.now_ts, daily.remaining_today_seconds)
            self.eta_lbl.set_text(f'→ {eta_str}')
            self.eta_lbl.show()
            self.pill.set_tooltip_text(
                f"{format_compact_hours(today_net)} / {format_compact_hours(daily.daily_target_seconds)} · {tr(lang, 'goal_eta_badge', eta=eta_str)}"
            )
        elif cfg.show_pill_eta and daily.done and self._daily_done_at_str:
            self.eta_lbl.set_text(f'✓ {self._daily_done_at_str}')
            self.eta_lbl.show()
            self.pill.set_tooltip_text(tr(lang, 'pace_done_at_text', time=self._daily_done_at_str))
        else:
            self.eta_lbl.hide()
            if daily.done:
                self.pill.set_tooltip_text(tr(lang, 'pace_done_text'))
            elif daily.daily_target_seconds > 0:
                eta_str = format_eta_clock(local.now_ts, daily.remaining_today_seconds)
                self.pill.set_tooltip_text(
                    f"{format_compact_hours(today_net)} / {format_compact_hours(daily.daily_target_seconds)} · {tr(lang, 'goal_eta_badge', eta=eta_str)}"
                )

        self._check_notifications(daily, today_net, p_net, target_h, p_start)

        if self._should_idle_flash(locked_now):
            idle_sec = self._get_effective_idle_seconds()
            self._start_idle_flash()
            self._apply_idle_flash_visuals()
            if idle_sec is not None:
                self.pill.set_tooltip_text(tr(lang, 'idle_flash_tooltip', idle=format_hms(idle_sec)))
        else:
            self._stop_idle_flash()

        if self.popup_win.get_visible():
            self.popup_win.update_content(local, self.linked_state, daily_done_at=self._daily_done_at_str)
        if self.history_win.get_visible():
            self.history_win.update_data(local, self.linked_state)

        return True
