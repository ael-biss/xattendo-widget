"""Automated headless unit tests for standalone Xattendo Desktop Widget."""

import ctypes
import datetime
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

from tests.helpers import encrypt_chromium_cookie as _encrypt_chromium_cookie

from xattendo_widget.constants import (
    ALERT_ICON_PATH,
    APPLICATIONS_DIR,
    AUTHOR_AVATAR_PATH,
    DEFAULT_ICON_PATH,
    DESKTOP_APP_ID,
    DESKTOP_ENTRY_FILE,
    DONE_ICON_PATH,
    GITHUB_REPO_URL,
    PIN_ICON_PATH,
    RELOAD_ICON_PATH,
)
from xattendo_widget.core.calculator import (
    attendo_period_bounds,
    build_day_active_segments,
    build_simulated_local_and_linked,
    calculate_daily_average_target,
    calculate_expected_recorded_hours,
    calculate_goal_progress,
    campus_today,
    can_add_off_day,
    clip_and_merge_intervals,
    compute_auto_daily_plan,
    compute_current_period_day,
    compute_effective_today_metrics,
    compute_period_goals_plan,
    compute_period_skipped_indices,
    format_compact_hours,
    format_dec_hours,
    format_eta_clock,
    format_hm,
    format_hms,
    max_weekly_off_days,
    merge_period_progress,
    min_working_days_for_hours,
    resolve_effective_period_target,
    resolve_period_bounds,
)
from xattendo_widget.i18n import STRINGS, format_date, format_short_date, is_rtl, normalize_lang, tr
from xattendo_widget.models import AttendanceDay, AttendancePeriod, LinkedAccountsState, UserConfig, normalize_hex_color, parse_hex_color
from xattendo_widget.services.sound_service import SoundService, build_alert_wav_bytes, clamp_sound_volume
from xattendo_widget.services.account_linker import (
    AccountLinker,
    format_cookie_header,
    has_intra_session_cookie,
    is_attendo_login_uri,
    is_signed_in_intra_uri,
    parse_attendo_profile_html,
    parse_intra_locations_json,
)
from xattendo_widget.services.browser_cookies import (
    _browser_order,
    _chromium_cookie_files,
    _derive_chromium_key,
    _read_chromium_db_version,
    clear_embedded_web_cookies,
    decrypt_chromium_value,
    read_attendo_tokens,
    read_embedded_attendo_tokens,
    read_embedded_intra_cookie_jar,
    read_intra_cookie_jars,
)
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.desktop_entry import (
    build_desktop_entry,
    ensure_desktop_entry,
    quote_desktop_exec_arg,
    resolve_launch_command,
)
from xattendo_widget.services.idle_monitor import IdleMonitor, XScreenSaverInfo
from xattendo_widget.services.session_tracker import (
    SessionTracker,
    compute_session_stats,
    compute_window_totals,
    merge_session_intervals,
    normalize_and_sum_locks,
)
from xattendo_widget.services.update_service import (
    UpdateInfo,
    UpdateService,
    extract_github_repo_slug,
    is_newer_version,
    parse_github_release_tag_from_location,
    parse_semver,
    parse_update_manifest,
    should_trigger_update_from_sse,
)
from xattendo_widget.services.x11_topbar import (
    GENERIC_EVENT,
    XI_RAW_BUTTON_PRESS,
    XI_RAW_BUTTON_RELEASE,
    XI_RAW_KEY_PRESS,
    XI_RAW_KEY_RELEASE,
    XI_RAW_MOTION,
    XEvent,
    XGenericEventCookie,
    XIRawEvent,
    X11TopBarInputMonitor,
    set_xi_mask,
)


class TestXattendoWidget(unittest.TestCase):
    def test_assets_exist_and_palettes_distinct(self):
        for path in (
            DEFAULT_ICON_PATH,
            DONE_ICON_PATH,
            ALERT_ICON_PATH,
            PIN_ICON_PATH,
            RELOAD_ICON_PATH,
            AUTHOR_AVATAR_PATH,
        ):
            self.assertTrue(os.path.exists(path), f'{path} missing')

        with open(AUTHOR_AVATAR_PATH, 'rb') as f:
            self.assertTrue(f.read(8).startswith(b'\x89PNG\r\n\x1a\n'))

        with open(DEFAULT_ICON_PATH, 'r', encoding='utf-8') as f:
            default_svg = f.read()
        with open(DONE_ICON_PATH, 'r', encoding='utf-8') as f:
            done_svg = f.read()
        with open(ALERT_ICON_PATH, 'r', encoding='utf-8') as f:
            alert_svg = f.read()

        self.assertIn('#3b82f6', default_svg)
        self.assertIn('#10b981', done_svg)
        self.assertNotIn('#3b82f6', done_svg)
        self.assertIn('#ef4444', alert_svg)
        self.assertNotIn('#3b82f6', alert_svg)

    def test_gtk_ui_smoke(self):
        if not os.environ.get('DISPLAY'):
            self.skipTest('No DISPLAY available')
        from run import AppController
        from xattendo_widget import __version__
        from xattendo_widget.ui.styles import install_css

        install_css()
        from xattendo_widget.ui.ring_widget import HeaderIcon
        for mode, expect_done in (('active', False), ('done', True)):
            ctrl = AppController(simulate=mode)
            try:
                pill = ctrl.pill
                self.assertIsNotNone(pill)
                cfg = pill.config_service.config
                cfg.period_target_hours = 30.0
                cfg.manual_daily_target_enabled = False
                cfg.manual_daily_targets = {}
                cfg.date_daily_targets = {}
                cfg.off_weekdays = []
                cfg.skipped_dates = []
                cfg.unskipped_dates = []
                cfg.pill_display_mode = 'time'
                cfg.show_daily_finish_on_pill = True
                pill._on_tick()
                self.assertEqual(pill.popup_win.version_lbl.get_text(), f'v{__version__}')
                self.assertIsInstance(pill.popup_win.pin_icon, HeaderIcon)
                self.assertIsInstance(pill.popup_win.refresh_icon, HeaderIcon)
                self.assertEqual(pill.name_lbl.get_visible(), expect_done)
                self.assertEqual(pill.ring_widget._state, 'done' if expect_done else 'active')
                if mode == 'active':
                    self.assertTrue(pill.eta_lbl.get_visible())
                    self.assertTrue(pill.eta_lbl.get_text().startswith('→ '))
                pill.popup_win.toggle_near(pill, pill.local_snapshot, pill.linked_state)
                self.assertTrue(pill.popup_win.get_visible())
                self.assertFalse(hasattr(pill.popup_win, 'nav_sessions_btn'))
                self.assertIsNone(pill.popup_win.stack.get_child_by_name('sessions'))
                self.assertTrue(len(pill.popup_win.today_date_lbl.get_text()) > 3)
                self.assertIn('of 7', pill.popup_win.today_day_pill.get_text())
                self.assertIsNotNone(pill.popup_win.days_bar._current_day)
                self.assertGreaterEqual(pill.popup_win.days_bar._current_day, 1)
                self.assertLessEqual(pill.popup_win.days_bar._current_day, 7)
                self.assertFalse(pill.popup_win.days_bar._show_labels)
                if mode == 'active':
                    # Peek animation starts on open and is cancelled on hover
                    self.assertIsNotNone(pill.popup_win._peek_source_id)
                    self.assertTrue(pill.popup_win._card_boxes['today'].get_style_context().has_class('peek'))
                    self.assertGreater(pill.popup_win.daily_progress._peek_alpha, 0.0)

                    # Default state (no hover)
                    self.assertIn('%', pill.popup_win.today_right_lbl.get_text())
                    self.assertFalse(pill.popup_win.today_hover_badge.get_visible())
                    self.assertTrue(pill.popup_win.today_locked_badge.get_visible())
                    self.assertIn('Locked', pill.popup_win.today_locked_lbl.get_text())
                    self.assertFalse(pill.popup_win.daily_progress._hovered)
                    self.assertIn('%', pill.popup_win.period_right_lbl.get_text())
                    self.assertFalse(pill.popup_win.period_hover_badge.get_visible())
                    self.assertFalse(pill.popup_win.period_progress._hovered)
                    self.assertIn('of 7 days', pill.popup_win.attendo_days_lbl.get_text())

                    # Hover states
                    pill.popup_win.set_card_hovered('today', True)
                    self.assertIsNone(pill.popup_win._peek_source_id)
                    self.assertFalse(pill.popup_win._card_boxes['today'].get_style_context().has_class('peek'))
                    self.assertEqual(pill.popup_win.daily_progress._peek_alpha, 0.0)
                    self.assertTrue(pill.popup_win.daily_progress._hovered)
                    self.assertIn('live', pill.popup_win.today_right_lbl.get_text())
                    self.assertIn('left', pill.popup_win.today_bottom_lbl.get_text())
                    self.assertFalse(pill.popup_win.today_locked_badge.get_visible())
                    self.assertTrue(pill.popup_win.today_hover_badge.get_visible())
                    self.assertIn('Done at', pill.popup_win.today_hover_badge.get_text())

                    pill.popup_win.set_card_hovered('period', True)
                    self.assertTrue(pill.popup_win.period_progress._hovered)
                    self.assertIn('days left', pill.popup_win.period_right_lbl.get_text())
                    self.assertIn('left', pill.popup_win.period_bottom_lbl.get_text())
                    self.assertTrue(pill.popup_win.period_hover_badge.get_visible())
                    self.assertIn('/ day', pill.popup_win.period_hover_badge.get_text())

                    pill.popup_win.set_card_hovered('attendo', True)
                    self.assertTrue(pill.popup_win.days_bar._show_labels)
                    self.assertIn('to go', pill.popup_win.attendo_days_lbl.get_text())

                    # Hit-testing over middle of windowed child widgets (HoverProgressBar / CountedDaysBar)
                    from gi.repository import Gtk as _GtkHit
                    for _ in range(10):
                        while _GtkHit.events_pending():
                            _GtkHit.main_iteration_do(False)
                    for expected_name, child_w in (
                        ('today', pill.popup_win.daily_progress),
                        ('period', pill.popup_win.period_progress),
                        ('attendo', pill.popup_win.days_bar),
                    ):
                        alloc = child_w.get_allocation()
                        coords = child_w.translate_coordinates(pill.popup_win, alloc.width / 2.0, alloc.height / 2.0)
                        self.assertIsNotNone(coords)
                        hit = pill.popup_win._update_hover_at_point(coords[0], coords[1])
                        self.assertEqual(hit, expected_name)
                        self.assertTrue(pill.popup_win._card_hovered[expected_name])
                        for other in ('today', 'period', 'attendo'):
                            if other != expected_name:
                                self.assertFalse(pill.popup_win._card_hovered[other])
                    self.assertIsNone(pill.popup_win._update_hover_at_point(0.0, 0.0))
                    self.assertFalse(any(pill.popup_win._card_hovered.values()))

                    # Bubbled child pointer/leave events must use PopupWindow coords, not child event.x/y
                    from types import SimpleNamespace
                    from gi.repository import Gdk as _GdkHit
                    dp_alloc = pill.popup_win.daily_progress.get_allocation()
                    dp_coords = pill.popup_win.daily_progress.translate_coordinates(
                        pill.popup_win, dp_alloc.width / 2.0, dp_alloc.height / 2.0
                    )
                    self.assertIsNotNone(dp_coords)
                    with patch.object(
                        pill.popup_win,
                        '_update_hover_from_pointer',
                        side_effect=lambda: (pill.popup_win._update_hover_at_point(dp_coords[0], dp_coords[1]), False)[1],
                    ):
                        pill.popup_win._on_window_pointer_event(
                            pill.popup_win, SimpleNamespace(x=10.0, y=10.0)
                        )
                        self.assertTrue(pill.popup_win._card_hovered['today'])
                        pill.popup_win._on_window_leave(
                            pill.popup_win,
                            SimpleNamespace(window=object(), detail=_GdkHit.NotifyType.NONLINEAR),
                        )
                        self.assertTrue(pill.popup_win._card_hovered['today'])
                    pill.popup_win._on_window_leave(
                        pill.popup_win,
                        SimpleNamespace(window=pill.popup_win.get_window(), detail=_GdkHit.NotifyType.NONLINEAR),
                    )
                    self.assertFalse(any(pill.popup_win._card_hovered.values()))
                elif mode == 'done':
                    self.assertEqual(pill.popup_win.today_right_lbl.get_text(), 'Done ✓')
                    self.assertFalse(pill.popup_win.period_hover_badge.get_visible())
                    pill.linked_state.target_hours = 24.0
                    pill.popup_win.update_content(pill.local_snapshot, pill.linked_state)
                    self.assertEqual(pill.popup_win.period_right_lbl.get_text(), 'Goal reached')
                pill.popup_win.hide()
                self.assertFalse(any(pill.popup_win._card_hovered.values()))
                self.assertFalse(pill.popup_win.daily_progress._hovered)
                self.assertFalse(pill.popup_win.period_progress._hovered)
                self.assertFalse(pill.popup_win.days_bar._show_labels)
                if mode == 'active':
                    pill.history_win.open_window(pill.local_snapshot, pill.linked_state)
                    self.assertTrue(pill.history_win.get_visible())
                    pill.history_win.hide()

                    from gi.repository import Gtk as _Gtk
                    self.assertIs(pill.settings_win, pill.popup_win.settings_panel)
                    self.assertIsInstance(pill.popup_win.settings_panel, _Gtk.Box)
                    self.assertFalse(pill.settings_win.contains_screen_point(100, 100))

                    # Switching to Settings via bottom nav keeps popup open, hides main header, and blocks outside dismiss
                    pill.popup_win.toggle_near(pill, pill.local_snapshot, pill.linked_state)
                    self.assertTrue(pill.popup_win.allows_outside_dismiss)
                    pill.popup_win.nav_settings_btn.clicked()
                    self.assertTrue(pill.popup_win.get_visible())
                    self.assertTrue(pill.settings_win.get_visible())
                    self.assertEqual(pill.popup_win.stack.get_visible_child_name(), 'settings')
                    self.assertFalse(pill.popup_win.main_header_wrap.get_visible())
                    self.assertTrue(pill.popup_win.nav_settings_btn.get_style_context().has_class('active'))
                    self.assertFalse(pill.popup_win.nav_overview_btn.get_style_context().has_class('active'))
                    self.assertFalse(pill.popup_win.allows_outside_dismiss)
                    pill.popup_win._opened_at = 0.0
                    pill.popup_win._on_focus_out(pill.popup_win, None)
                    self.assertTrue(pill.popup_win.get_visible())

                    # Cancel returns to Overview inside the same popup card
                    pill.settings_win.cancel_btn.clicked()
                    self.assertTrue(pill.popup_win.get_visible())
                    self.assertEqual(pill.popup_win.stack.get_visible_child_name(), 'overview')
                    self.assertTrue(pill.popup_win.main_header_wrap.get_visible())
                    self.assertTrue(pill.popup_win.allows_outside_dismiss)
                    self.assertTrue(pill.popup_win.nav_overview_btn.get_style_context().has_class('active'))
                    pill.popup_win._on_focus_out(pill.popup_win, None)
                    self.assertFalse(pill.popup_win.get_visible())

                    # Re-open directly on Settings (simulating right-click)
                    pill.settings_win.open_window(pill.linked_state)
                    self.assertTrue(pill.popup_win.get_visible())
                    self.assertTrue(pill.settings_win.get_visible())
                    self.assertEqual(set(pill.settings_win._period_day_buttons.keys()), {None, 0, 1, 2, 3, 4, 5, 6})
                    self.assertIn('none', pill.settings_win._browser_buttons)
                    self.assertIsNotNone(pill.settings_win.clear_cookies_btn)
                    self.assertIsNotNone(pill.settings_win.relink_btn)
                    self.assertIsNotNone(pill.settings_win.refresh_combo)
                    for removed in (
                        'intra_login_entry',
                        'attendo_token_entry',
                        'period_target_spin',
                        'open_intra_btn',
                        'open_attendo_btn',
                    ):
                        self.assertFalse(hasattr(pill.settings_win, removed))
                    for rev in (
                        pill.settings_win.acc_sync_revealer,
                        pill.settings_win.acc_adv_revealer,
                        pill.settings_win.display_adv_revealer,
                        pill.settings_win.off_days_revealer,
                        pill.settings_win.idle_trigger_revealer,
                        pill.settings_win.overlay_more_revealer,
                        pill.settings_win.about_maint_revealer,
                        pill.settings_win.day_editor_revealer,
                    ):
                        self.assertFalse(rev.get_reveal_child())
                    self.assertIsNone(pill.settings_win._selected_goal_date)
                    self.assertEqual(set(pill.settings_win._tab_buttons.keys()), {'general', 'goals', 'alerts', 'about'})
                    for tab_name in ('general', 'goals', 'alerts', 'about'):
                        pill.settings_win._switch_tab(tab_name)
                        self.assertEqual(pill.settings_win.settings_stack.get_visible_child_name(), tab_name)
                    pill.settings_win._switch_tab('general')

                    self.assertTrue(hasattr(pill.settings_win, 'idle_flash_switch'))
                    self.assertEqual(
                        pill.settings_win.idle_flash_switch.get_active(),
                        pill.config_service.config.idle_flash_enabled,
                    )
                    for attr in (
                        'idle_min_spin',
                        'idle_sec_spin',
                        'idle_overlay_switch',
                        'idle_opacity_scale',
                        'idle_overlay_size_scale',
                        'overlay_size_preview',
                        '_overlay_size_preset_buttons',
                        'idle_preview_btn',
                        '_overlay_color_buttons',
                        'period_target_stepper',
                        'default_target_stepper',
                        'day_target_stepper',
                        '_goal_slot_tiles',
                        '_goal_mode_buttons',
                        '_weekly_off_buttons',
                        'day_off_switch',
                        'silence_idle_off_days_switch',
                        'goals_summary_box',
                        'sound_switch',
                        'sound_preset_combo',
                        'sound_volume_scale',
                        'sound_test_btn',
                    ):
                        self.assertTrue(hasattr(pill.settings_win, attr))
                    self.assertEqual(len(pill.settings_win._goal_slot_tiles), 7)
                    self.assertEqual(set(pill.settings_win._overlay_size_preset_buttons.keys()), {'small', 'medium', 'large', 'full'})
                    from gi.repository import Gtk as _Gtk
                    self.assertEqual(pill.popup_win.pin_icon.get_halign(), _Gtk.Align.CENTER)
                    self.assertEqual(pill.popup_win.pin_icon.get_valign(), _Gtk.Align.CENTER)
                    self.assertEqual(pill.popup_win.refresh_icon.get_halign(), _Gtk.Align.CENTER)
                    self.assertEqual(pill.popup_win.refresh_icon.get_valign(), _Gtk.Align.CENTER)
                    self.assertIsNotNone(pill.popup_win.pin_icon._svg_pixbuf)
                    self.assertGreaterEqual(pill.popup_win.pin_icon._svg_pixbuf.get_width(), 48)
                    self.assertIsNotNone(pill.popup_win.refresh_icon._svg_pixbuf)
                    self.assertGreaterEqual(pill.popup_win.refresh_icon._svg_pixbuf.get_width(), 48)
                    self.assertIsNotNone(pill.popup_win.pin_icon._rsvg_handle)
                    self.assertIsNotNone(pill.popup_win.refresh_icon._rsvg_handle)
                    self.assertEqual(
                        pill.settings_win.idle_overlay_switch.get_active(),
                        pill.config_service.config.idle_overlay_enabled,
                    )
                    self.assertEqual(
                        int(round(pill.settings_win.idle_opacity_scale.get_value())),
                        int(round(pill.config_service.config.idle_overlay_opacity * 100)),
                    )
                    self.assertEqual(
                        int(round(pill.settings_win.idle_overlay_size_scale.get_value())),
                        pill.config_service.config.idle_overlay_size_pct,
                    )
                    self.assertEqual(
                        pill.settings_win.sound_switch.get_active(),
                        pill.config_service.config.sound_enabled,
                    )
                    self.assertEqual(
                        int(round(pill.settings_win.sound_volume_scale.get_value())),
                        pill.config_service.config.sound_volume,
                    )
                    pill.settings_win.acc_sync_btn.clicked()
                    self.assertTrue(pill.settings_win.acc_sync_revealer.get_reveal_child())
                    pill.settings_win.acc_adv_btn.clicked()
                    self.assertTrue(pill.settings_win.acc_adv_revealer.get_reveal_child())
                    pill.settings_win.about_maint_btn.clicked()
                    self.assertTrue(pill.settings_win.about_maint_revealer.get_reveal_child())
                    self.assertFalse(pill.settings_win.is_modal_open)
                    pill.settings_win._is_child_modal_open = lambda: True
                    self.assertTrue(pill.settings_win.is_modal_open)
                    pill.settings_win._is_child_modal_open = pill.web_login_win.get_visible

                    self.assertIsNotNone(pill.settings_win.author_card)
                    self.assertIsNotNone(pill.settings_win.author_avatar)
                    self.assertIsNotNone(pill.settings_win.author_name_lbl)
                    self.assertIsNotNone(pill.settings_win.author_role_badge)
                    self.assertIsNotNone(pill.settings_win.author_github_btn)
                    opened_urls = []
                    orig_open_url = pill.settings_win.on_open_url
                    pill.settings_win.on_open_url = lambda url: opened_urls.append(url)
                    try:
                        pill.settings_win.author_github_btn.clicked()
                        self.assertEqual(opened_urls, [GITHUB_REPO_URL])
                    finally:
                        pill.settings_win.on_open_url = orig_open_url

                    pill.settings_win.close_window()

                    # Onboarding / Quick Guide smoke test (without mutating user's config.json)
                    self.assertFalse(pill.onboarding_win.get_visible())
                    pill.onboarding_win.open_guide(0)
                    self.assertTrue(pill.onboarding_win.get_visible())
                    self.assertEqual(pill.onboarding_win.current_step, 0)
                    pill.onboarding_win._go_next()
                    self.assertEqual(pill.onboarding_win.current_step, 1)
                    pill.onboarding_win._go_next()
                    self.assertEqual(pill.onboarding_win.current_step, 2)
                    pill.onboarding_win._go_back()
                    self.assertEqual(pill.onboarding_win.current_step, 1)
                    pill.onboarding_win._go_next()
                    pill.onboarding_win._go_next()
                    self.assertEqual(pill.onboarding_win.current_step, 3)

                    orig_save = pill.config_service.save
                    orig_done = pill.config_service.config.onboarding_completed
                    pill.config_service.save = lambda notify=True: None
                    try:
                        pill.onboarding_win.complete_and_close()
                        self.assertFalse(pill.onboarding_win.get_visible())
                        self.assertTrue(pill.config_service.config.onboarding_completed)
                    finally:
                        pill.config_service.config.onboarding_completed = orig_done
                        pill.config_service.save = orig_save
            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()

        # Forced update simulation smoke test
        ctrl_upd = AppController(simulate='update')
        try:
            pill = ctrl_upd.pill
            self.assertIsNotNone(pill)
            sim_info = UpdateInfo(version='9.9.9', download_url='simulate://update', notes='Test notes', mandatory=True)
            pill._apply_pending_update(sim_info)
            pill.popup_win.toggle_near(pill, pill.local_snapshot, pill.linked_state)
            self.assertTrue(pill.popup_win.get_visible())
            self.assertTrue(pill.popup_win.is_force_update_active)
            self.assertEqual(pill.popup_win.stack.get_visible_child_name(), 'update')
            self.assertFalse(pill.popup_win.nav_overview_btn.get_sensitive())
            self.assertFalse(pill.popup_win.nav_settings_btn.get_sensitive())
            pill.popup_win._switch_page('overview')
            self.assertEqual(pill.popup_win.stack.get_visible_child_name(), 'update')
            self.assertTrue(pill.pill.get_style_context().has_class('update-required'))

            # Optional update keeps tabs enabled and shows Overview banner
            opt_info = UpdateInfo(version='9.9.9', download_url='simulate://update', mandatory=False)
            pill._apply_pending_update(opt_info)
            self.assertFalse(pill.popup_win.is_force_update_active)
            self.assertTrue(pill.popup_win.nav_overview_btn.get_sensitive())
            self.assertTrue(pill.popup_win.update_banner_box.get_visible())
        finally:
            if ctrl_upd.pill is not None:
                ctrl_upd.pill.cleanup()

        # Pre-lock idle flash simulation smoke test (without mutating user's config.json)
        ctrl_idle = AppController(simulate='idle')
        try:
            pill = ctrl_idle.pill
            self.assertIsNotNone(pill)
            self.assertTrue(pill._idle_flashing)
            self.assertTrue(pill.pill.get_style_context().has_class('idle-warning'))
            self.assertTrue(pill.pill.get_style_context().has_class('idle-flash-on'))
            self.assertEqual(pill.ring_widget._state, 'alert_bright')
            if pill.config_service.config.idle_overlay_enabled:
                self.assertTrue(pill.idle_overlay.get_visible())
                self.assertEqual(
                    pill.idle_overlay._color_hex,
                    normalize_hex_color(pill.config_service.config.idle_overlay_color),
                )
                self.assertAlmostEqual(
                    pill.idle_overlay._opacity,
                    pill.config_service.config.idle_overlay_opacity,
                    places=2,
                )

            pill._on_idle_flash_step()
            self.assertFalse(pill.pill.get_style_context().has_class('idle-flash-on'))
            self.assertEqual(pill.ring_widget._state, 'alert')
            if pill.config_service.config.idle_overlay_enabled:
                self.assertFalse(pill.idle_overlay._phase_on)

            # Disabling in config stops flashing and restores base state
            orig_save = pill.config_service.save
            orig_flash_en = pill.config_service.config.idle_flash_enabled
            orig_overlay_en = pill.config_service.config.idle_overlay_enabled
            orig_hidden = pill._hidden_by_env
            pill.config_service.save = lambda notify=True: None
            try:
                pill.config_service.config.idle_overlay_enabled = False
                pill._on_config_changed(pill.config_service.config)
                self.assertFalse(pill.idle_overlay.get_visible())

                pill.config_service.config.idle_flash_enabled = False
                pill._on_config_changed(pill.config_service.config)
                self.assertFalse(pill._idle_flashing)
                self.assertFalse(pill.pill.get_style_context().has_class('idle-warning'))
                self.assertEqual(pill.ring_widget._state, 'active')
                self.assertFalse(pill.idle_overlay.get_visible())

                # Re-enable, then verify fullscreen video (_hidden_by_env) still allows overlay when enabled,
                # while idle_overlay_enabled=False or locked_now=True suppresses it.
                pill.config_service.config.idle_flash_enabled = True
                pill.config_service.config.idle_overlay_enabled = True
                pill._on_config_changed(pill.config_service.config)
                self.assertTrue(pill._idle_flashing)
                pill._hidden_by_env = True
                self.assertTrue(pill._should_idle_flash(locked_now=False))
                pill.config_service.config.idle_overlay_enabled = False
                self.assertFalse(pill._should_idle_flash(locked_now=False))
                pill.config_service.config.idle_overlay_enabled = True
                pill._hidden_by_env = False
                self.assertFalse(pill._should_idle_flash(locked_now=True))

                pill.simulate = None
                pill._on_user_activity()
                self.assertFalse(pill._idle_flashing)
                self.assertFalse(pill.idle_overlay.get_visible())
            finally:
                pill._hidden_by_env = orig_hidden
                pill.config_service.config.idle_overlay_enabled = orig_overlay_en
                pill.config_service.config.idle_flash_enabled = orig_flash_en
                pill.config_service.save = orig_save
        finally:
            if ctrl_idle.pill is not None:
                ctrl_idle.pill.cleanup()

    def test_i18n_parity_and_rtl(self):
        en_keys = set(STRINGS['en'].keys())
        self.assertEqual(en_keys, set(STRINGS['fr'].keys()))
        self.assertEqual(en_keys, set(STRINGS['ar'].keys()))
        self.assertFalse(is_rtl('en'))
        self.assertTrue(is_rtl('ar'))
        self.assertEqual(normalize_lang('FR'), 'fr')
        self.assertEqual(tr('en', 'logtime_title'), 'Logtime')
        self.assertTrue(len(format_date(campus_today(), 'ar')) > 0)
        for lang_code in ('en', 'fr', 'ar'):
            self.assertTrue(len(format_short_date(datetime.date(2026, 11, 28), lang_code)) > 3)

        # Current period day helper: linked vs unlinked
        local_d, linked_d = build_simulated_local_and_linked('active')
        self.assertEqual(compute_current_period_day(local_d, linked_d), (4, 7, False))
        local_done, linked_done = build_simulated_local_and_linked('done')
        self.assertEqual(compute_current_period_day(local_done, linked_done), (5, 7, False))
        local_u, _ = build_simulated_local_and_linked('unlinked')
        local_u.period_start = '2026-11-26'
        self.assertEqual(compute_current_period_day(local_u, None, today_iso='2026-11-28'), (3, 7, False))

    def test_schedule_account_sync_preserves_update_and_onboarding_timers(self):
        if not os.environ.get('DISPLAY'):
            self.skipTest('No DISPLAY available')
        try:
            from run import AppController
        except ImportError:
            self.skipTest('PyGObject (gi) not installed')
        with patch('xattendo_widget.ui.pill_window.is_x11_session', return_value=False):
            ctrl = AppController(simulate='active')
            try:
                pill = ctrl.pill
                pill._update_check_source_id = 99991
                pill._onboarding_timer_id = 99992
                with patch('gi.repository.GLib.source_remove') as mock_remove:
                    pill._schedule_account_sync()
                removed_ids = [call.args[0] for call in mock_remove.call_args_list]
                self.assertNotIn(99991, removed_ids)
                self.assertNotIn(99992, removed_ids)
                self.assertEqual(pill._update_check_source_id, 99991)
                self.assertEqual(pill._onboarding_timer_id, 99992)
                pill._update_check_source_id = None
                pill._onboarding_timer_id = None
            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()


if __name__ == '__main__':
    unittest.main()
