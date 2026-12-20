"""GTK pill widget and child-window construction for PillWindow."""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

import datetime
import time
from typing import Optional, Set

from xattendo_widget.core.calculator import campus_today
from xattendo_widget.models import LinkedAccountsState, LocalTrackerSnapshot
from xattendo_widget.services.dev_logger import log_dev_event
from xattendo_widget.services.idle_monitor import IdleMonitor
from xattendo_widget.services.update_service import UpdateInfo
from xattendo_widget.services.x11_topbar import X11TopBarInputMonitor
from xattendo_widget.ui.idle_overlay import IdleFlashOverlay
from xattendo_widget.ui.pill.island_animator import PillIslandAnimator
from xattendo_widget.ui.pill.scheduler import NotificationEvaluator

from xattendo_widget import __version__, is_dev_version
from xattendo_widget.constants import APP_NAME, DEFAULT_SOUND_PRESET
from xattendo_widget.i18n import is_rtl, tr
from xattendo_widget.ui.history_window import HistoryWindow
from xattendo_widget.ui.onboarding_window import OnboardingWindow
from xattendo_widget.ui.popup_window import PopupWindow
from xattendo_widget.ui.ring_widget import ProgressRing
from xattendo_widget.ui.settings_window import SettingsPanel
from xattendo_widget.ui.styles import apply_rtl_layout, enable_rgba
from xattendo_widget.ui.web_login_window import WebLoginWindow


def init_pill_state(
    pill,
    initial_linked: Optional[LinkedAccountsState],
    initial_triggered_events: Optional[Set[str]],
    idle_monitor: Optional[IdleMonitor],
) -> None:
    pill._tick_source_id: Optional[int] = None
    pill._sync_source_id: Optional[int] = None
    pill._onboarding_timer_id: Optional[int] = None
    pill._update_check_source_id: Optional[int] = None
    pill._x11_monitor: Optional[X11TopBarInputMonitor] = None
    pill._idle_monitor = idle_monitor or IdleMonitor()
    pill._ring_base_fraction: float = 0.0
    pill._ring_base_state: str = "active"
    pill.idle_overlay = IdleFlashOverlay()
    pill._pending_update: Optional[UpdateInfo] = None
    pill._notified_update_ver: str = ""
    pill._hidden_by_env = False
    pill._syncing = False
    pill._sync_gen: int = 0

    pill.local_snapshot: Optional[LocalTrackerSnapshot] = None
    pill.linked_state: Optional[LinkedAccountsState] = initial_linked
    pill.triggered_events: Set[str] = (
        set(initial_triggered_events) if initial_triggered_events else set()
    )
    pill.notifier = NotificationEvaluator(pill.triggered_events)
    pill._last_poll_mono: float = 0.0
    pill._last_update_check_mono: Optional[float] = None
    pill._last_campus_day: datetime.date = campus_today()
    pill._daily_done_at_str: Optional[str] = None
    pill._was_daily_done: Optional[bool] = None

    pill._pos_x: int = 0
    pill._pos_y: int = 0

    # Floating-mode GTK drag state
    pill._dragging = False
    pill._drag_moved = False
    pill._drag_start_x = 0.0
    pill._drag_start_y = 0.0
    pill._win_start_x = 0
    pill._win_start_y = 0

    # Top-bar XInput2 raw interaction state
    pill._raw_dragging = False
    pill._raw_drag_button = 0
    pill._raw_drag_moved = False
    pill._raw_drag_start_x = 0
    pill._raw_drag_start_y = 0
    pill._raw_win_start_x = 0
    pill._raw_hovered = False
    pill._manual_sync_pulse = False
    pill.island_animator = PillIslandAnimator(pill)


def build_pill_ui_and_windows(pill) -> None:
    pill.get_style_context().add_class("xattendo-transparent")
    pill.set_title(APP_NAME)
    pill.set_decorated(False)
    pill.set_keep_above(True)
    pill.set_skip_taskbar_hint(True)
    pill.set_skip_pager_hint(True)
    pill.set_accept_focus(False)
    pill.set_resizable(False)
    pill.stick()
    enable_rgba(pill)

    event_box = Gtk.EventBox()
    event_box.set_visible_window(False)
    if not pill._top_bar_mode:
        event_box.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        event_box.connect("button-press-event", pill._on_button_press)
        event_box.connect("button-release-event", pill._on_button_release)
        event_box.connect("motion-notify-event", pill._on_motion)
        event_box.connect(
            "enter-notify-event",
            lambda *_: (pill.island_animator.set_hovered(True), False)[1],
        )
        event_box.connect(
            "leave-notify-event",
            lambda *_: (pill.island_animator.set_hovered(False), False)[1],
        )

    spacing = 6 if pill._top_bar_mode else 8
    pill.pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
    pill.pill.get_style_context().add_class("xattendo-pill")
    if pill._top_bar_mode:
        pill.pill.get_style_context().add_class("top-bar-mode")
    event_box.add(pill.pill)
    pill.add(event_box)

    ring_size = 16 if pill._top_bar_mode else 18
    pill.ring_widget = ProgressRing(size=ring_size)
    pill.ring_widget.set_valign(Gtk.Align.CENTER)
    pill.pill.pack_start(pill.ring_widget, False, False, 0)

    pill._name_revealer = Gtk.Revealer()
    pill._name_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_RIGHT)
    pill._name_revealer.set_transition_duration(220)
    pill._name_revealer.set_reveal_child(False)
    pill._name_revealer.set_no_show_all(True)
    name_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)

    pill.name_lbl = Gtk.Label(
        label=tr(pill.config_service.config.language, "pill_done")
    )
    pill.name_lbl.get_style_context().add_class("xattendo-pill-name")
    pill.name_lbl.set_no_show_all(True)
    name_box.pack_start(pill.name_lbl, False, False, 0)

    pill.sep_lbl = Gtk.Label(label="|")
    pill.sep_lbl.get_style_context().add_class("xattendo-pill-sep")
    pill.sep_lbl.set_no_show_all(True)
    name_box.pack_start(pill.sep_lbl, False, False, 0)
    name_box.show()
    pill._name_revealer.add(name_box)
    pill.pill.pack_start(pill._name_revealer, False, False, 0)

    pill.time_lbl = Gtk.Label(label="00:00:00")
    pill.time_lbl.set_direction(Gtk.TextDirection.LTR)
    pill.time_lbl.get_style_context().add_class("xattendo-pill-time")
    pill.pill.pack_start(pill.time_lbl, False, False, 0)

    pill._eta_revealer = Gtk.Revealer()
    pill._eta_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_LEFT)
    pill._eta_revealer.set_transition_duration(220)
    pill._eta_revealer.set_reveal_child(False)
    pill._eta_revealer.set_no_show_all(True)
    pill.eta_lbl = Gtk.Label(label="")
    pill.eta_lbl.set_direction(Gtk.TextDirection.LTR)
    pill.eta_lbl.get_style_context().add_class("xattendo-pill-eta")
    pill.eta_lbl.set_no_show_all(True)
    pill._eta_revealer.add(pill.eta_lbl)
    pill.pill.pack_start(pill._eta_revealer, False, False, 0)

    pill.dev_badge = None
    if is_dev_version(__version__):
        pill.dev_badge = Gtk.Label(label="DEV")
        pill.dev_badge.set_direction(Gtk.TextDirection.LTR)
        pill.dev_badge.set_valign(Gtk.Align.CENTER)
        pill.dev_badge.set_tooltip_text(f"v{__version__}")
        pill.dev_badge.get_style_context().add_class("xattendo-pill-dev")
        pill.pill.pack_start(pill.dev_badge, False, False, 0)

    pill.web_login_win = WebLoginWindow(
        config_service=pill.config_service,
        on_credentials_captured=pill._on_web_credentials_captured,
        on_open_external=pill.system_service.open_url,
    )
    pill.onboarding_win = OnboardingWindow(
        config_service=pill.config_service,
        on_open_web_login=pill.web_login_win.open_login,
    )
    pill.settings_panel = SettingsPanel(
        config_service=pill.config_service,
        update_service=pill.update_service,
        on_reset_position=pill.reset_position,
        on_sync_accounts=pill._on_manual_refresh,
        on_open_url=pill.system_service.open_url,
        on_top_bar_mode_changed=pill._handle_top_bar_mode_changed,
        on_top_bar_preset=pill.apply_top_bar_preset,
        on_reload_app=pill.reload_app,
        on_quit_app=pill.quit_app,
        on_open_web_login=pill.web_login_win.open_login,
        is_child_modal_open=pill.web_login_win.get_visible,
        on_open_guide=lambda: pill.onboarding_win.open_guide(
            0,
            calibration_pending=bool(
                pill.local_snapshot and pill.local_snapshot.calibration_pending
            ),
        ),
        on_clear_cookies_and_sync=pill.clear_cookies_and_sync,
        on_request_recalibration=pill.request_recalibration,
        on_preview_idle_overlay=pill._preview_idle_overlay,
        on_test_sound=lambda vol, preset=DEFAULT_SOUND_PRESET: pill.sound_service.play_preview(
            vol, kind=preset
        ),
    )
    pill.settings_win = pill.settings_panel
    pill.history_win = HistoryWindow(
        config_service=pill.config_service,
        on_refresh=pill._on_manual_refresh,
    )
    pill.popup_win = PopupWindow(
        config_service=pill.config_service,
        on_open_settings=lambda: pill.popup_win.open_near(
            pill, pill._current_local_for_ui(), pill.linked_state, page="settings"
        ),
        on_open_history=lambda: pill.history_win.open_window(
            pill._current_local_for_ui(), pill.linked_state
        ),
        on_open_url=pill.system_service.open_url,
        on_refresh=pill._on_manual_refresh,
        on_reload=pill.reload_app,
        on_quit=pill.quit_app,
        on_open_web_login=pill.web_login_win.open_login,
        update_service=pill.update_service,
        on_restart_after_update=pill.restart_after_update,
        settings_panel=pill.settings_panel,
        on_dismiss_calibration=pill.dismiss_calibration_banner,
    )

    pill.connect("size-allocate", pill._on_size_allocate)
    pill.config_service.subscribe(pill._on_config_changed)


def on_pill_config_changed(pill, cfg) -> None:
    log_dev_event(
        "config",
        "config_changed",
        {
            "idle_flash_enabled": cfg.idle_flash_enabled,
            "idle_flash_seconds": cfg.idle_flash_seconds,
            "idle_overlay_enabled": cfg.idle_overlay_enabled,
            "sound_enabled": cfg.sound_enabled,
            "top_bar_mode": cfg.top_bar_mode,
        },
    )
    if not cfg.idle_flash_enabled:
        pill._stop_idle_flash()
    elif pill._idle_flashing:
        pill._apply_idle_flash_visuals()
    if cfg.position_locked:
        pill._raw_dragging = False
        pill._raw_drag_button = 0
        pill._dragging = False
    apply_rtl_layout(
        pill, is_rtl(cfg.language), ltr_widgets=(pill.time_lbl, pill.eta_lbl)
    )
    pill.onboarding_win.apply_language(cfg.language)
    pill.web_login_win.apply_language(cfg.language)
    pill.popup_win.apply_language(cfg.language)
    pill.history_win.apply_language(cfg.language)
    if not pill.simulate:
        try:
            pill.local_snapshot = pill.session_tracker.poll(
                closing=False,
                period_bounds=pill._resolved_period_bounds(),
                onboarding_completed=cfg.onboarding_completed,
            )
            pill._last_poll_mono = time.monotonic()
        except Exception:
            pass
    pill._schedule_account_sync()
    pill._on_tick()


def update_pill_env_visibility(pill) -> None:
    if not pill._top_bar_mode or not pill._x11_monitor:
        return False
    screensaver_active = pill._x11_monitor.screensaver_active
    fullscreen_active = pill._x11_monitor.is_fullscreen_active()
    should_hide = screensaver_active or fullscreen_active
    if should_hide and not pill._hidden_by_env:
        pill._hidden_by_env = True
        log_dev_event(
            "ui",
            "pill_hidden_by_env",
            {
                "screensaver_active": screensaver_active,
                "fullscreen_active": fullscreen_active,
            },
        )
        if screensaver_active or not (
            pill.config_service.config.idle_overlay_enabled
            or pill.config_service.config.sound_enabled
        ):
            pill._stop_idle_flash()
        pill._raw_dragging = False
        pill._set_raw_hover(False)
        pill.popup_win.hide()
        pill.hide()
    elif not should_hide and pill._hidden_by_env:
        pill._hidden_by_env = False
        log_dev_event(
            "ui",
            "pill_restored_from_env",
            {
                "screensaver_active": screensaver_active,
                "fullscreen_active": fullscreen_active,
            },
        )
        pill.show_all()
        nx, ny = pill._clamp_position(pill._pos_x, pill._top_bar_y())
        pill._move_to(nx, ny)
    return False

    # --- Floating Mode GTK Pointer Handlers ---
