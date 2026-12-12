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

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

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


def _encrypt_chromium_cookie(plaintext: bytes, secret: bytes = b'peanuts') -> bytes:
    key = _derive_chromium_key(secret)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(b' ' * 16))
    enc = cipher.encryptor()
    return b'v10' + enc.update(padded) + enc.finalize()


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

    def test_duration_formatting(self):
        self.assertEqual(format_hm(None), '—')
        self.assertEqual(format_hm(0), '0m')
        self.assertEqual(format_hm(14 * 60), '14m')
        self.assertEqual(format_hm(5 * 3600 + 12 * 60 + 45), '5h 12m')
        self.assertEqual(format_compact_hours(0.23 * 3600), '13m')
        self.assertEqual(format_compact_hours(0.46 * 3600), '27m')
        self.assertEqual(format_compact_hours(3 * 3600 + 36 * 60), '3h 36m')
        self.assertEqual(format_compact_hours(7 * 3600), '7h')
        self.assertEqual(format_dec_hours(0.23 * 3600), '13m')
        self.assertEqual(format_dec_hours(3 * 3600 + 36 * 60), '3.60h')
        self.assertEqual(format_hms(None), '--:--:--')
        self.assertEqual(format_hms(3661), '01:01:01')

    def test_chromium_cookie_decryption_v24_and_legacy(self):
        key = _derive_chromium_key(b'peanuts')
        # Legacy db_version < 24
        blob_v20 = _encrypt_chromium_cookie(b'my_secret_token')
        self.assertEqual(decrypt_chromium_value(blob_v20, key, db_version=20), 'my_secret_token')

        # Modern db_version >= 24 (32-byte host digest prefix)
        host_digest = b'A' * 32
        blob_v24 = _encrypt_chromium_cookie(host_digest + b'modern_token_123')
        self.assertEqual(decrypt_chromium_value(blob_v24, key, db_version=24), 'modern_token_123')

        # Chromium meta table version detection
        with sqlite3.connect(':memory:') as conn:
            conn.execute('CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)')
            conn.execute("INSERT INTO meta (key, value) VALUES ('version', '24')")
            self.assertEqual(_read_chromium_db_version(conn), 24)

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

    def test_session_tracker_locks_and_windows(self):
        merged = merge_session_intervals(
            [[1000.0, 1200.0]],
            [[900.0, 950.0], [1000.5, 1300.0], [1500.0, None]],
            session_start=980.0,
            now_ts=1600.0,
        )
        self.assertEqual(merged, [[1000.0, 1300.0], [1500.0, None]])

        locked_sec, lock_cnt, _ = normalize_and_sum_locks(merged, 980.0, 1600.0, 1600.0)
        self.assertEqual(lock_cnt, 2)
        self.assertAlmostEqual(locked_sec, 400.0, places=2)

        sessions = {
            'host|c1|1000': {
                'host': 'c3r3p4.1337.ma',
                'session_id': 'c1',
                'start_ts': 1000.0,
                'end_ts': None,
                'last_seen': 2000.0,
                'closed': False,
                'locked': False,
                'intervals': [[1200.0, 1300.0], [1500.0, 1700.0]],
            }
        }
        st = compute_session_stats(sessions['host|c1|1000'], True, 2000.0)
        self.assertTrue(st.live)
        self.assertFalse(st.locked_now)
        self.assertAlmostEqual(st.gross_sec, 1000.0, places=2)
        self.assertAlmostEqual(st.locked_sec, 300.0, places=2)
        self.assertAlmostEqual(st.net_sec, 700.0, places=2)

        wt = compute_window_totals(sessions, 'host|c1|1000', 0.0, 2000.0, 2000.0)
        self.assertEqual(wt.sessions, 1)
        self.assertAlmostEqual(wt.net_seconds, 700.0, places=2)

    def test_session_tracker_merges_live_estimate_readonly(self):
        now_ts = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            le_path = tmp_path / 'le_sessions.json'
            le_payload = {
                'version': 1,
                'sessions': {
                    'c3r3p4|c21|100': {
                        'host': 'c3r3p4.1337.ma',
                        'session_id': 'c21',
                        'start_ts': now_ts - 3600.0,
                        'end_ts': now_ts - 1800.0,
                        'last_seen': now_ts - 1800.0,
                        'closed': True,
                        'locked': False,
                        'intervals': [[now_ts - 3000.0, now_ts - 2400.0]],
                    }
                },
            }
            le_path.write_text(json.dumps(le_payload), encoding='utf-8')
            tracker = SessionTracker(
                ledger_path=tmp_path / 'x_sessions.json',
                lock_path=tmp_path / 'x_sessions.lock',
                live_estimate_path=le_path,
                seat0_path=tmp_path / 'missing_seat0.json',
            )
            snap = tracker.poll(now_ts=now_ts)
            self.assertGreaterEqual(snap.period.net_seconds, 1200.0)
            self.assertTrue(any(s.session_id == 'c21' and not s.live for s in snap.recent_sessions))
            # live_estimate ledger untouched
            self.assertEqual(json.loads(le_path.read_text(encoding='utf-8')), le_payload)

    def test_attendo_and_intra_parsers_and_fusion(self):
        rsc_payload = json.dumps([
            1,
            (
                '{"login":"ael-biss","todayHoursEstimation":"03:36","todayHours":null,'
                '"periods":['
                '{"weekStart":"2026-11-19","weekEnd":"2026-11-25","total":15.0,'
                '"daily":[{"date":"2026-11-19","hours":7.0,"counted":true},'
                '{"date":"2026-11-20","hours":8.0,"counted":true}]}'
                ']}'
            ),
        ])
        html = (
            '<html><body>'
            '<p>Attendance target 30h per counted-day period</p>'
            f'<script>self.__next_f.push({rsc_payload})</script>'
            '</body></html>'
        )
        parsed = parse_attendo_profile_html(html)
        self.assertEqual(parsed.login, 'ael-biss')
        self.assertEqual(parsed.target_hours, 30.0)
        self.assertEqual(parsed.current.total, 15.0)
        self.assertEqual(parsed.current.counted_days, 2)

        intra = parse_intra_locations_json({'2026-11-22': '04:30:38'})
        self.assertEqual(intra['2026-11-22'], 4 * 3600 + 30 * 60 + 38)

        _local, linked = build_simulated_local_and_linked('active')
        p_net, target_h, _s, _e, pct, left_h = merge_period_progress(
            3 * 3600,
            3 * 3600 + 36 * 60,
            linked,
            fallback_target_hours=30.0,
            today_iso=campus_today().isoformat(),
        )
        self.assertEqual(target_h, 30.0)
        self.assertAlmostEqual(p_net / 3600.0, 21.6, places=2)
        self.assertAlmostEqual(pct, 72.0, places=1)
        self.assertAlmostEqual(left_h, 8.4, places=1)

    def test_compute_effective_today_metrics(self):
        local, linked = build_simulated_local_and_linked('active')
        # Simulate morning hours: Intra has 7.28h gross, local tracker only saw 4.51h gross, 1.03h locked
        linked.intra_today_seconds = 7.28 * 3600.0
        local.today = type(local.today)(
            net_seconds=3.48 * 3600.0,
            locked_seconds=1.03 * 3600.0,
            gross_seconds=4.51 * 3600.0,
            sessions=1,
        )
        net, gross, locked = compute_effective_today_metrics(local, linked, now_ts=linked.fetched_at)
        self.assertAlmostEqual(gross / 3600.0, 7.28, places=2)
        self.assertAlmostEqual(locked / 3600.0, 1.03, places=2)
        self.assertAlmostEqual(net / 3600.0, 6.25, places=2)

        # Active ticking (+30s advances net & gross by 30s)
        net2, gross2, locked2 = compute_effective_today_metrics(local, linked, now_ts=linked.fetched_at + 30.0)
        self.assertAlmostEqual(net2 - net, 30.0, places=2)
        self.assertAlmostEqual(gross2 - gross, 30.0, places=2)
        self.assertAlmostEqual(locked2, locked, places=2)

        # Locked ticking (+30s to both gross and locked -> net stays paused)
        local.today = type(local.today)(
            net_seconds=3.48 * 3600.0,
            locked_seconds=1.03 * 3600.0 + 30.0,
            gross_seconds=4.51 * 3600.0 + 30.0,
            sessions=1,
        )
        net3, _g3, locked3 = compute_effective_today_metrics(local, linked, now_ts=linked.fetched_at + 30.0)
        self.assertAlmostEqual(net3, net, places=2)
        self.assertAlmostEqual(locked3 - locked, 30.0, places=2)

        # Attendo-only fallback when Intra is unlinked
        linked.intra_linked = False
        linked.intra_today_seconds = None
        linked.attendo_recorded_today_seconds = 6 * 3600.0
        linked.attendo_live_seconds = None
        net_att, gross_att, _l_att = compute_effective_today_metrics(local, linked, now_ts=linked.fetched_at)
        self.assertEqual(net_att, 6 * 3600.0)
        self.assertGreaterEqual(gross_att, net_att + locked3)

        # Unlinked fallback uses local tracker directly
        net_u, gross_u, locked_u = compute_effective_today_metrics(local, None)
        self.assertEqual(net_u, local.today.net_seconds)
        self.assertEqual(gross_u, local.today.gross_seconds)
        self.assertEqual(locked_u, local.today.locked_seconds)

    def test_session_tracker_merges_sqlite_day_locks_without_double_count(self):
        now_ts = datetime.datetime.now().replace(hour=14, minute=0, second=0, microsecond=0).timestamp()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shared_db = tmp_path / 'locks.sqlite3'
            with sqlite3.connect(shared_db) as db:
                db.execute('CREATE TABLE intervals (username TEXT, start REAL, end REAL, is_open INTEGER)')
                # Morning lock: 600s, plus overlapping lock that should merge cleanly
                db.execute('INSERT INTO intervals VALUES (?, ?, ?, 0)', ('ael-biss', now_ts - 1800, now_ts - 1200))
                db.execute('INSERT INTO intervals VALUES (?, ?, ?, 0)', ('ael-biss', now_ts - 1500, now_ts - 1100))

            snap = SessionTracker._build_snapshot(
                sessions={},
                baselines={},
                current_key=None,
                now_ts=now_ts,
                username='ael-biss',
                shared_db=shared_db,
                legacy_db=tmp_path / 'missing_legacy.sqlite3',
            )
            self.assertEqual(len(snap.today_locks), 1)
            self.assertAlmostEqual(snap.today.locked_seconds, 700.0, places=1)

    def test_calculate_daily_average_target(self):
        # 24h prior across 4/7 days, 30h target -> 6h / 3d = 2.0h daily target
        local, linked = build_simulated_local_and_linked('done')
        day_after_4 = (datetime.date.fromisoformat(linked.current_period.start) + datetime.timedelta(days=4)).isoformat()

        d_half = calculate_daily_average_target(local, linked, 1.0 * 3600.0, today_iso=day_after_4)
        self.assertAlmostEqual(d_half.remaining_period_hours, 6.0, places=2)
        self.assertEqual(d_half.remaining_days, 3)
        self.assertAlmostEqual(d_half.daily_target_seconds, 2.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_half.remaining_today_seconds, 1.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_half.fraction, 0.5, places=2)
        self.assertFalse(d_half.done)

        d_done = calculate_daily_average_target(local, linked, 2.0 * 3600.0, today_iso=day_after_4)
        self.assertEqual(d_done.remaining_today_seconds, 0.0)
        self.assertEqual(d_done.fraction, 1.0)
        self.assertTrue(d_done.done)

        # 18h prior across 3/7 days, 30h target -> 12h / 4d = 3.0h daily target
        local_a, linked_a = build_simulated_local_and_linked('active')
        today_iso = campus_today().isoformat()
        d_act = calculate_daily_average_target(local_a, linked_a, 2.1 * 3600.0, today_iso=today_iso)
        self.assertAlmostEqual(d_act.remaining_period_hours, 12.0, places=2)
        self.assertEqual(d_act.remaining_days, 4)
        self.assertAlmostEqual(d_act.daily_target_seconds, 3.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_act.fraction, 0.7, places=2)
        self.assertFalse(d_act.done)

        # Target < 30h is clamped to 30h hard floor; 30h prior -> done=True immediately
        linked.target_hours = 24.0
        d_clamped = calculate_daily_average_target(local, linked, 0.0, today_iso=day_after_4)
        self.assertAlmostEqual(d_clamped.remaining_period_hours, 6.0, places=2)
        self.assertFalse(d_clamped.done)

        linked.current_period = AttendancePeriod(
            label='Current period',
            start=linked.current_period.start,
            end=linked.current_period.end,
            total=30.0,
            days=[
                *linked.current_period.days[:-1],
                AttendanceDay(linked.current_period.days[-1].date, 12.0, True),
            ],
        )
        d_full = calculate_daily_average_target(local, linked, 0.0, today_iso=day_after_4)
        self.assertEqual(d_full.daily_target_seconds, 0.0)
        self.assertEqual(d_full.fraction, 1.0)
        self.assertTrue(d_full.done)

        # Unlinked fallback
        local_u, _ = build_simulated_local_and_linked('unlinked')
        d_unlinked = calculate_daily_average_target(local_u, None, 2.0 * 3600.0, fallback_target_hours=30.0)
        self.assertGreater(d_unlinked.daily_target_seconds, 0.0)
        self.assertFalse(d_unlinked.done)

    def test_eta_and_day_active_segments(self):
        # 14:00 + 2h 49m = 16:49
        now_dt = datetime.datetime(2026, 11, 22, 14, 0, 0, tzinfo=datetime.timezone.utc)
        eta = format_eta_clock(now_dt.timestamp(), 2 * 3600 + 49 * 60)
        self.assertEqual(eta, '16:49')

        local, _ = build_simulated_local_and_linked('active', now_ts=now_dt.timestamp())
        w_start, w_end, segs, ts = build_day_active_segments(local, now_ts=now_dt.timestamp())
        self.assertLess(w_start, w_end)
        self.assertEqual(ts, now_dt.timestamp())
        # Session has a lock interval in the middle, so it splits into 2 active blocks
        self.assertEqual(len(segs), 2)
        total_active = sum(b - a for a, b in segs)
        self.assertAlmostEqual(total_active, local.current_session.net_sec, places=1)

    def test_attendo_period_bounds_and_resolution(self):
        # Sunday 2026-11-22 -> default neutral Mon-Sun: 2026-11-16 to 2026-11-22
        dt = datetime.datetime(2026, 11, 22, 18, 0, 0)
        start_d, end_d = attendo_period_bounds(dt)
        self.assertEqual(start_d.isoformat(), '2026-11-16')
        self.assertEqual(end_d.isoformat(), '2026-11-22')

        # Explicit Thu-Wed (weekday=3)
        start_thu, end_wed = attendo_period_bounds(dt, start_weekday=3)
        self.assertEqual(start_thu.isoformat(), '2026-11-19')
        self.assertEqual(end_wed.isoformat(), '2026-11-25')

        # Explicit Sat-Fri (weekday=5)
        start_sat, end_fri = attendo_period_bounds(dt, start_weekday=5)
        self.assertEqual(start_sat.isoformat(), '2026-11-21')
        self.assertEqual(end_fri.isoformat(), '2026-11-27')

        # Priority 1: Live Attendo current_period overrides fallback weekday and cache
        linked_sat = LinkedAccountsState(
            attendo_linked=True,
            current_period=AttendancePeriod('Current period', '2026-11-21', '2026-11-27', 6.0, []),
        )
        r_s, r_e = resolve_period_bounds(
            now_dt=dt,
            linked=linked_sat,
            period_start_weekday=3,
            cached_period_start='2026-11-19',
            cached_period_end='2026-11-25',
        )
        self.assertEqual((r_s.isoformat(), r_e.isoformat()), ('2026-11-21', '2026-11-27'))

        # Priority 2: Derived from live previous_period when current_period is None
        linked_prev = LinkedAccountsState(
            attendo_linked=True,
            current_period=None,
            previous_period=AttendancePeriod('Previous period', '2026-11-14', '2026-11-20', 30.0, []),
        )
        r_s2, r_e2 = resolve_period_bounds(now_dt=dt, linked=linked_prev)
        self.assertEqual((r_s2.isoformat(), r_e2.isoformat()), ('2026-11-21', '2026-11-27'))

        # Priority 3: Explicit period_start_weekday when unlinked
        r_s3, r_e3 = resolve_period_bounds(
            now_dt=dt,
            linked=None,
            period_start_weekday=5,
            cached_period_start='2026-11-19',
            cached_period_end='2026-11-25',
        )
        self.assertEqual((r_s3.isoformat(), r_e3.isoformat()), ('2026-11-21', '2026-11-27'))

        # Priority 4: Cached Attendo period (both inside and advancing past cached_end)
        r_s4, r_e4 = resolve_period_bounds(
            now_dt=dt,
            linked=None,
            period_start_weekday=None,
            cached_period_start='2026-11-21',
            cached_period_end='2026-11-27',
        )
        self.assertEqual((r_s4.isoformat(), r_e4.isoformat()), ('2026-11-21', '2026-11-27'))

        dt_next = datetime.datetime(2026, 11, 29, 12, 0, 0)
        r_s5, r_e5 = resolve_period_bounds(
            now_dt=dt_next,
            linked=None,
            period_start_weekday=None,
            cached_period_start='2026-11-21',
            cached_period_end='2026-11-27',
        )
        self.assertEqual((r_s5.isoformat(), r_e5.isoformat()), ('2026-11-28', '2026-12-04'))

        # Priority 5: Neutral Mon-Sun fallback
        r_s6, r_e6 = resolve_period_bounds(now_dt=dt, linked=None)
        self.assertEqual((r_s6.isoformat(), r_e6.isoformat()), ('2026-11-16', '2026-11-22'))

    def test_per_user_attendo_parser_and_no_local_period_leakage(self):
        # 1. Descending-order & duplicated periods, ISO timestamp dates, Sat-Fri student period
        rsc_payload = json.dumps([
            1,
            (
                '{"login":"other-student","todayHoursEstimation":"02:00","todayHours":null,'
                '"periods":['
                '{"weekStart":"2026-11-28T00:00:00.000Z","weekEnd":"2026-12-04T23:59:59.000Z","total":2.0,'
                '"daily":[{"date":"2026-11-28T00:00:00.000Z","hours":2.0,"counted":false}]},'
                '{"weekStart":"2026-11-21","weekEnd":"2026-11-27","total":30.0,'
                '"daily":['
                '{"date":"2026-11-21","hours":5.0,"counted":true},'
                '{"date":"2026-11-22","hours":5.0,"counted":true},'
                '{"date":"2026-11-23","hours":4.0,"counted":true},'
                '{"date":"2026-11-24","hours":4.0,"counted":true},'
                '{"date":"2026-11-25","hours":4.0,"counted":true},'
                '{"date":"2026-11-26","hours":4.0,"counted":true},'
                '{"date":"2026-11-27","hours":4.0,"counted":true}'
                ']},'
                '{"weekStart":"2026-11-28","weekEnd":"2026-12-04","total":2.0,'
                '"daily":[{"date":"2026-11-28","hours":2.0,"counted":false}]}'
                ']}'
            ),
        ])
        html = f'<html><body><script>self.__next_f.push({rsc_payload})</script></body></html>'
        parsed = parse_attendo_profile_html(html, today_iso='2026-11-28')
        self.assertEqual(parsed.login, 'other-student')
        self.assertIsNotNone(parsed.current)
        self.assertEqual(parsed.current.start, '2026-11-28')
        self.assertEqual(parsed.current.end, '2026-12-04')
        self.assertIsNotNone(parsed.previous)
        self.assertEqual(parsed.previous.start, '2026-11-21')

        # 2. Completed 7/7 period ending yesterday -> synthesizes new Day 1 period
        rsc_completed = json.dumps([
            1,
            (
                '{"login":"other-student","todayHoursEstimation":null,"todayHours":null,'
                '"periods":['
                '{"weekStart":"2026-11-21","weekEnd":"2026-11-27","total":30.0,'
                '"daily":['
                '{"date":"2026-11-21","hours":5.0,"counted":true},'
                '{"date":"2026-11-22","hours":5.0,"counted":true},'
                '{"date":"2026-11-23","hours":4.0,"counted":true},'
                '{"date":"2026-11-24","hours":4.0,"counted":true},'
                '{"date":"2026-11-25","hours":4.0,"counted":true},'
                '{"date":"2026-11-26","hours":4.0,"counted":true},'
                '{"date":"2026-11-27","hours":4.0,"counted":true}'
                ']}'
                ']}'
            ),
        ])
        html_completed = f'<html><body><script>self.__next_f.push({rsc_completed})</script></body></html>'
        parsed_day1 = parse_attendo_profile_html(html_completed, today_iso='2026-11-28')
        self.assertIsNotNone(parsed_day1.current)
        self.assertEqual((parsed_day1.current.start, parsed_day1.current.end), ('2026-11-28', '2026-12-04'))
        self.assertEqual(parsed_day1.current.total, 0.0)
        self.assertEqual(parsed_day1.current.days, [])
        self.assertIsNotNone(parsed_day1.previous)
        self.assertEqual(parsed_day1.previous.start, '2026-11-21')

        # 3. Completed 7/7 period where today IS Day 7 -> retains as current
        parsed_day7 = parse_attendo_profile_html(html_completed, today_iso='2026-11-27')
        self.assertIsNotNone(parsed_day7.current)
        self.assertEqual(parsed_day7.current.start, '2026-11-21')
        self.assertEqual(parsed_day7.current.counted_days, 7)

        # 4. merge_period_progress must NOT leak local_period_sec when Attendo is linked
        linked_day1 = LinkedAccountsState(
            attendo_linked=True,
            target_hours=30.0,
            current_period=parsed_day1.current,
            previous_period=parsed_day1.previous,
        )
        p_net, target_h, s_str, e_str, pct, left_h = merge_period_progress(
            local_period_sec=14.0 * 3600.0,
            local_today_sec=2.0 * 3600.0,
            linked=linked_day1,
            today_iso='2026-11-28',
        )
        self.assertEqual((s_str, e_str), ('2026-11-28', '2026-12-04'))
        self.assertAlmostEqual(p_net / 3600.0, 2.0, places=2)
        self.assertAlmostEqual(left_h, 28.0, places=2)
        self.assertAlmostEqual(pct, (2.0 / 30.0) * 100.0, places=1)

        # 5. Daily average target & current period day for synthesized Day 1, freeze day, and custom period_bounds
        local, _ = build_simulated_local_and_linked('unlinked')
        d_day1 = calculate_daily_average_target(local, linked_day1, 2.0 * 3600.0, today_iso='2026-11-28')
        self.assertEqual(d_day1.remaining_days, 7)
        self.assertAlmostEqual(d_day1.daily_target_seconds, (30.0 / 7.0) * 3600.0, places=1)
        self.assertEqual(compute_current_period_day(local, linked_day1, today_iso='2026-11-28'), (1, 7, False))

        # Uncounted freeze day mid-period: 2 counted days before today -> Day 3 of 7, 5 remaining days
        linked_freeze = LinkedAccountsState(
            attendo_linked=True,
            target_hours=30.0,
            current_period=AttendancePeriod(
                'Current period',
                '2026-11-21',
                '2026-11-27',
                10.0,
                [
                    AttendanceDay('2026-11-21', 5.0, True),
                    AttendanceDay('2026-11-22', 0.0, False),
                    AttendanceDay('2026-11-23', 5.0, True),
                ],
            ),
        )
        d_freeze = calculate_daily_average_target(local, linked_freeze, 1.0 * 3600.0, today_iso='2026-11-24')
        self.assertEqual(d_freeze.remaining_days, 5)
        self.assertAlmostEqual(d_freeze.remaining_period_hours, 20.0, places=2)
        self.assertEqual(compute_current_period_day(local, linked_freeze, today_iso='2026-11-24'), (3, 7, False))

        # SessionTracker._build_snapshot honors custom period_bounds
        now_dt = datetime.datetime(2026, 11, 28, 14, 0, 0, tzinfo=datetime.timezone.utc)
        snap_custom = SessionTracker._build_snapshot(
            sessions={},
            baselines={},
            current_key=None,
            now_ts=now_dt.timestamp(),
            period_bounds=(datetime.date(2026, 11, 28), datetime.date(2026, 12, 4)),
        )
        self.assertEqual((snap_custom.period_start, snap_custom.period_end), ('2026-11-28', '2026-12-04'))

    def test_goal_rounding_and_clip(self):
        p = calculate_goal_progress(6 * 3600 + 35 * 60, 7 * 3600)
        self.assertTrue(p.reached)
        self.assertEqual(calculate_expected_recorded_hours(5 * 3600 + 35 * 60), 6)
        self.assertEqual(clip_and_merge_intervals([(90, 150), (140, 220)], 100, 200), [(100, 200)])

    def test_config_roundtrip_and_clamping(self):
        cfg = UserConfig(
            refresh_interval_seconds=90,
            pill_display_mode='hours',
            browser_preference='brave',
            period_target_hours=42.0,
            intra_login='ael-biss',
            attendo_token='tok_xyz',
            show_pill_eta=False,
            idle_flash_enabled=True,
            idle_flash_seconds=185,
            idle_overlay_enabled=False,
            idle_overlay_color='#38BDF8',
            idle_overlay_opacity=0.6,
            onboarding_completed=True,
            language='fr',
            period_start_weekday=5,
            cached_period_start='2026-11-21',
            cached_period_end='2026-11-27',
        )
        restored = UserConfig.from_dict(cfg.to_dict())
        self.assertEqual(restored.refresh_interval_seconds, 90)
        self.assertEqual(restored.pill_display_mode, 'hours')
        self.assertEqual(restored.browser_preference, 'brave')
        self.assertEqual(restored.period_target_hours, 42.0)
        self.assertEqual(restored.intra_login, 'ael-biss')
        self.assertEqual(restored.attendo_token, 'tok_xyz')
        self.assertFalse(restored.show_pill_eta)
        self.assertTrue(restored.idle_flash_enabled)
        self.assertEqual(restored.idle_flash_seconds, 185)
        self.assertFalse(restored.idle_overlay_enabled)
        self.assertEqual(restored.idle_overlay_color, '#38bdf8')
        self.assertAlmostEqual(restored.idle_overlay_opacity, 0.6, places=2)
        self.assertTrue(restored.onboarding_completed)
        self.assertEqual(restored.language, 'fr')
        self.assertEqual(restored.period_start_weekday, 5)
        self.assertEqual(restored.cached_period_start, '2026-11-21')
        self.assertEqual(restored.cached_period_end, '2026-11-27')
        self.assertTrue(UserConfig.from_dict({}).show_pill_eta)
        self.assertFalse(UserConfig().idle_flash_enabled)
        self.assertFalse(UserConfig.from_dict({}).idle_flash_enabled)
        self.assertEqual(UserConfig.from_dict({}).idle_flash_seconds, 270)
        self.assertTrue(UserConfig.from_dict({}).idle_overlay_enabled)
        self.assertEqual(UserConfig.from_dict({}).idle_overlay_color, '#ef4444')
        self.assertAlmostEqual(UserConfig.from_dict({}).idle_overlay_opacity, 0.25, places=2)
        self.assertFalse(UserConfig.from_dict({}).onboarding_completed)
        self.assertIsNone(UserConfig.from_dict({}).period_start_weekday)

        clamped = UserConfig.from_dict({
            'refreshIntervalSeconds': 5,
            'periodTargetHours': 999,
            'pillDisplayMode': 'invalid',
            'browserPreference': 'safari',
            'language': 'xx',
            'periodStartWeekday': True,
            'cachedPeriodStart': 'not-a-date',
            'cachedPeriodEnd': '2026-11-27T12:00:00Z',
            'idleFlashSeconds': 1,
            'idleOverlayOpacity': 2.5,
            'idleOverlayColor': 'red',
        })
        self.assertEqual(clamped.idle_flash_seconds, 5)
        self.assertAlmostEqual(clamped.idle_overlay_opacity, 0.85, places=2)
        self.assertEqual(clamped.idle_overlay_color, '#ef4444')
        self.assertEqual(UserConfig.from_dict({'idleFlashSeconds': 99999, 'idleOverlayOpacity': 0.0}).idle_flash_seconds, 300)
        self.assertAlmostEqual(UserConfig.from_dict({'idleOverlayOpacity': 0.0}).idle_overlay_opacity, 0.05, places=2)
        self.assertEqual(clamped.refresh_interval_seconds, 30)
        self.assertEqual(clamped.period_target_hours, 200.0)
        self.assertEqual(clamped.pill_display_mode, 'hms')
        self.assertEqual(clamped.browser_preference, 'auto')
        self.assertEqual(clamped.language, 'en')
        self.assertIsNone(clamped.period_start_weekday)
        self.assertEqual(clamped.cached_period_start, '')
        self.assertEqual(clamped.cached_period_end, '2026-11-27')
        self.assertIsNone(UserConfig.from_dict({'periodStartWeekday': 9}).period_start_weekday)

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

    def test_idle_overlay_color_parsing(self):
        self.assertEqual(normalize_hex_color('#38BDF8'), '#38bdf8')
        self.assertEqual(normalize_hex_color('invalid'), '#ef4444')
        r, g, b = parse_hex_color('#38bdf8')
        self.assertAlmostEqual(r, 0x38 / 255.0, places=3)
        self.assertAlmostEqual(g, 0xbd / 255.0, places=3)
        self.assertAlmostEqual(b, 0xf8 / 255.0, places=3)

    def test_x11_topbar_structs_and_masks(self):
        buf = (ctypes.c_ubyte * 4)()
        set_xi_mask(buf, XI_RAW_KEY_PRESS)
        set_xi_mask(buf, XI_RAW_KEY_RELEASE)
        set_xi_mask(buf, XI_RAW_BUTTON_PRESS)
        set_xi_mask(buf, XI_RAW_BUTTON_RELEASE)
        set_xi_mask(buf, XI_RAW_MOTION)
        self.assertTrue(buf[XI_RAW_KEY_PRESS >> 3] & (1 << (XI_RAW_KEY_PRESS & 7)))
        self.assertTrue(buf[XI_RAW_KEY_RELEASE >> 3] & (1 << (XI_RAW_KEY_RELEASE & 7)))
        self.assertTrue(buf[XI_RAW_BUTTON_PRESS >> 3] & (1 << (XI_RAW_BUTTON_PRESS & 7)))
        self.assertGreaterEqual(ctypes.sizeof(XEvent), 24 * ctypes.sizeof(ctypes.c_long))
        self.assertGreater(ctypes.sizeof(XGenericEventCookie), 0)
        self.assertGreater(ctypes.sizeof(XIRawEvent), 0)

    def test_idle_monitor_and_keyboard_mouse_signals(self):
        self.assertGreater(ctypes.sizeof(XScreenSaverInfo), 0)

        monitor = IdleMonitor()
        # 1. Both libXss and record_activity present -> uses min(sys_idle, event_idle)
        with patch.object(monitor, '_query_xss_idle_seconds', return_value=300.0), \
             patch.object(monitor, '_query_mutter_idle_seconds', return_value=None):
            monitor.record_activity(mono_ts=100.0)
            self.assertAlmostEqual(monitor.get_idle_seconds(now_mono=110.0), 10.0, places=2)
            self.assertAlmostEqual(monitor.get_idle_seconds(now_mono=500.0), 300.0, places=2)

        # 2. Fallback to Mutter DBus when libXss is unavailable
        with patch.object(monitor, '_query_xss_idle_seconds', return_value=None), \
             patch.object(monitor, '_query_mutter_idle_seconds', return_value=275.0):
            monitor._last_activity_mono = None
            self.assertAlmostEqual(monitor.get_idle_seconds(now_mono=500.0), 275.0, places=2)

        # 3. X11TopBarInputMonitor fires on_activity on keyboard & mouse events without reading keycodes
        events = [
            (XI_RAW_KEY_PRESS, 0),
            (XI_RAW_KEY_RELEASE, 0),
            (XI_RAW_MOTION, 0),
            (XI_RAW_BUTTON_PRESS, 4),  # scroll wheel up
        ]
        activity_calls = []

        class _FakeLibX11:
            def __init__(self, ev_list):
                self._ev_list = list(ev_list)
                self._cur = None
                self.get_data_calls = 0

            def XPending(self, _dpy):
                return len(self._ev_list)

            def XNextEvent(self, _dpy, ev_ptr):
                evtype, detail = self._ev_list.pop(0)
                self._cur = (evtype, detail)
                ev = ctypes.cast(ev_ptr, ctypes.POINTER(XEvent)).contents
                ev.type = GENERIC_EVENT
                ev.xcookie.extension = 131
                ev.xcookie.evtype = evtype

            def XGetEventData(self, _dpy, cookie_ptr):
                self.get_data_calls += 1
                raw = XIRawEvent()
                raw.detail = self._cur[1]
                self._raw_ref = raw
                cookie = ctypes.cast(cookie_ptr, ctypes.POINTER(XGenericEventCookie)).contents
                cookie.data = ctypes.cast(ctypes.pointer(raw), ctypes.c_void_p).value
                return 1

            def XFreeEventData(self, _dpy, _cookie_ptr):
                return None

        for ev_item in events:
            fake_x11 = _FakeLibX11([ev_item])
            top_mon = X11TopBarInputMonitor(
                on_button_press=lambda *_a: None,
                on_button_release=lambda *_a: None,
                on_motion=lambda *_a: None,
                on_activity=lambda: activity_calls.append(ev_item[0]),
            )
            top_mon._dpy = 1
            top_mon._xi_opcode = 131
            top_mon._libx11 = fake_x11
            with patch.object(top_mon, 'query_pointer', return_value=(10, 10, 0)):
                top_mon._on_x11_io(None, 0)
            if ev_item[0] in (XI_RAW_KEY_PRESS, XI_RAW_KEY_RELEASE):
                self.assertEqual(fake_x11.get_data_calls, 0)

        self.assertEqual(activity_calls, [XI_RAW_KEY_PRESS, XI_RAW_KEY_RELEASE, XI_RAW_MOTION, XI_RAW_BUTTON_PRESS])

    def test_web_login_cookie_header_and_browser_order(self):
        hdr = format_cookie_header([
            ('session_id', 'abc'),
            ('empty', ''),
            ('session_id', 'xyz'),
            ('locale', 'en'),
        ])
        self.assertEqual(hdr, 'session_id=xyz; locale=en')

        auto_order = _browser_order('auto')
        for br in ('brave', 'firefox', 'chrome', 'chromium', 'vivaldi', 'opera', 'edge'):
            self.assertIn(br, auto_order)
            self.assertIsInstance(_chromium_cookie_files(br), list)

        if os.environ.get('DISPLAY'):
            from unittest.mock import MagicMock
            from xattendo_widget.ui.web_login_window import WebLoginWindow

            cfg_svc = MagicMock()
            cfg_svc.config = UserConfig()
            captured = []
            win = WebLoginWindow(
                config_service=cfg_svc,
                on_credentials_captured=lambda att, intra: captured.append((att, intra)),
                on_open_external=lambda _url: None,
            )
            try:
                self.assertFalse(hasattr(win, '_maybe_schedule_auto_close'))
                self.assertFalse(hasattr(win, '_auto_close_id'))

                class _FakeCookie:
                    def __init__(self, name, value):
                        self._name = name
                        self._value = value

                    def get_name(self):
                        return self._name

                    def get_value(self):
                        return self._value

                    def get_expires(self):
                        return None

                cm = MagicMock()
                cm.get_cookies_finish.side_effect = [
                    [_FakeCookie('student_token', 'tok_abc')],
                    [_FakeCookie('_intra_42_session_production', 'sess_xyz')],
                ]
                win.show_all()
                with patch('xattendo_widget.ui.web_login_window.GLib.timeout_add') as mock_timeout:
                    win._on_attendo_cookies(cm, object(), 'https://attendo.1337.ma/profile')
                    win._on_intra_cookies_profile(cm, object(), 'https://profile.intra.42.fr/', [])
                    mock_timeout.assert_not_called()
                self.assertTrue(win._got_attendo)
                self.assertTrue(win._got_intra)
                self.assertTrue(win.get_visible())

                # Window exit (×) button syncs and closes
                captured.clear()
                self.assertTrue(win._on_delete(win, None))
                self.assertFalse(win.get_visible())
                self.assertIn(('', ''), captured)

                # Sync & Close button syncs and closes
                win.show_all()
                captured.clear()
                win._on_done_clicked()
                self.assertFalse(win.get_visible())
                self.assertIn(('', ''), captured)
            finally:
                win.destroy()

    def test_update_semver_and_simulations(self):
        self.assertEqual(parse_semver('v1.2.3'), (1, 2, 3))
        self.assertTrue(is_newer_version('v1.0.1', '1.0.0'))

        gh_mand = parse_update_manifest({
            'tag_name': 'v2.0.0',
            'body': 'Bug fixes and improvements',
            'assets': [{'name': 'xattendo-widget.pyz', 'browser_download_url': 'https://example.com/app.pyz'}],
        })
        self.assertIsNotNone(gh_mand)
        self.assertTrue(gh_mand.mandatory)
        self.assertEqual(gh_mand.version, 'v2.0.0')

        gh_opt = parse_update_manifest({
            'tag_name': 'v2.0.1',
            'body': '[optional] Minor polish',
            'assets': [{'name': 'xattendo-widget.pyz', 'browser_download_url': 'https://example.com/app.pyz'}],
        })
        self.assertIsNotNone(gh_opt)
        self.assertFalse(gh_opt.mandatory)

        custom_opt = parse_update_manifest({
            'version': '2.1.0',
            'download_url': 'https://example.com/2.1.0.pyz',
            'mandatory': False,
        })
        self.assertIsNotNone(custom_opt)
        self.assertFalse(custom_opt.mandatory)

        custom_mand = parse_update_manifest({
            'version': '2.2.0',
            'download_url': 'https://example.com/2.2.0.pyz',
        })
        self.assertIsNotNone(custom_mand)
        self.assertTrue(custom_mand.mandatory)

        for mode in ('active', 'locked', 'done', 'unlinked'):
            local, linked = build_simulated_local_and_linked(mode)
            self.assertIsNotNone(local.current_session)
            if mode == 'locked':
                self.assertTrue(local.current_session.locked_now)
            if mode == 'unlinked':
                self.assertFalse(linked.attendo_linked)
                self.assertFalse(linked.intra_linked)

    def test_browserless_uri_and_session_helpers(self):
        self.assertTrue(is_signed_in_intra_uri('https://profile-v3.intra.42.fr/'))
        self.assertTrue(is_signed_in_intra_uri('https://profile-v3.intra.42.fr/users/ael-biss'))
        self.assertTrue(is_signed_in_intra_uri('https://profile.intra.42.fr/'))
        self.assertTrue(is_signed_in_intra_uri('https://projects.intra.42.fr/'))

        self.assertFalse(is_signed_in_intra_uri('https://signin.intra.42.fr/'))
        self.assertFalse(is_signed_in_intra_uri('https://auth.42.fr/auth/realms/students-42/protocol/openid-connect/auth'))
        self.assertFalse(is_signed_in_intra_uri('https://api.intra.42.fr/v2/me'))
        self.assertFalse(is_signed_in_intra_uri('https://profile.intra.42.fr/users/sign_in'))
        self.assertFalse(is_signed_in_intra_uri('https://profile.intra.42.fr/users/auth/keycloak_student/callback'))
        self.assertFalse(is_signed_in_intra_uri('https://attendo.1337.ma/students/profile'))

        self.assertTrue(is_attendo_login_uri('https://attendo.1337.ma/students/login'))
        self.assertTrue(is_attendo_login_uri('https://attendo.1337.ma/students/login?next=/students/profile'))
        self.assertFalse(is_attendo_login_uri('https://attendo.1337.ma/students/profile'))
        self.assertFalse(is_attendo_login_uri('https://profile-v3.intra.42.fr/'))

        self.assertTrue(has_intra_session_cookie([('_intra_42_session_production', 'abc123')]))
        self.assertFalse(has_intra_session_cookie([('_intra_42_session_production', '')]))
        self.assertFalse(has_intra_session_cookie([('cf_clearance', 'xyz')]))

    def test_embedded_web_cookies_and_browserless_sync(self):
        now = int(time.time())
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / 'web_cookies.sqlite'
            with sqlite3.connect(db_path) as conn:
                conn.execute(
                    'CREATE TABLE moz_cookies ('
                    'id INTEGER PRIMARY KEY, name TEXT, value TEXT, host TEXT, path TEXT, '
                    'expiry INTEGER, lastAccessed INTEGER, isSecure INTEGER, isHttpOnly INTEGER, sameSite INTEGER)'
                )
                conn.execute(
                    'INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)',
                    ('student_token', 'expired_tok', 'attendo.1337.ma', '/', now - 60, 1),
                )
                conn.execute(
                    'INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)',
                    ('student_token', 'valid_tok_1', 'attendo.1337.ma', '/', now + 3600, 1),
                )
                conn.execute(
                    'INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)',
                    ('_intra_42_session_production', 'intra_sess_ok', '.intra.42.fr', '/', now + 3600, 1),
                )
                conn.execute(
                    'INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)',
                    ('cf_clearance', 'cf_ok', '.42.fr', '/', now + 3600, 1),
                )
                conn.execute(
                    'INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)',
                    ('_mkra_stck', 'stale_mkra', 'translate.intra.42.fr', '/', now - 10, 1),
                )

            tokens = read_embedded_attendo_tokens(db_path)
            self.assertEqual(tokens, ['valid_tok_1'])

            jar = read_embedded_intra_cookie_jar(db_path)
            self.assertIsNotNone(jar)
            jar_names = {c.name for c in jar}
            self.assertEqual(jar_names, {'_intra_42_session_production', 'cf_clearance'})

            # End-to-end browserless AccountLinker.sync_sync (only web_cookies.sqlite, no external browsers, empty config tokens)
            today_iso = campus_today().isoformat()
            rsc_payload = json.dumps([
                1,
                (
                    '{"login":"ael-biss","todayHoursEstimation":"02:00","todayHours":null,'
                    '"periods":['
                    f'{{"weekStart":"{today_iso}","weekEnd":"{today_iso}","total":4.0,'
                    f'"daily":[{{"date":"{today_iso}","hours":4.0,"counted":false}}]}}'
                    ']}'
                ),
            ])
            attendo_html = (
                '<html><body><p>Attendance target 30h per counted-day period</p>'
                f'<script>self.__next_f.push({rsc_payload})</script></body></html>'
            ).encode('utf-8')
            intra_json = json.dumps({today_iso: '02:30:00'}).encode('utf-8')

            class _FakeResp:
                def __init__(self, data: bytes) -> None:
                    self._data = data

                def read(self, _limit: int = -1) -> bytes:
                    return self._data

                def __enter__(self):
                    return self

                def __exit__(self, *_args):
                    return False

            class _FakeOpener:
                def open(self, req, timeout=10):
                    url = req.full_url
                    if 'attendo.1337.ma' in url:
                        self.seen_attendo_cookie = req.get_header('Cookie')
                        return _FakeResp(attendo_html)
                    if 'translate.intra.42.fr' in url:
                        return _FakeResp(intra_json)
                    raise AssertionError(f'Unexpected URL: {url}')

            with patch('xattendo_widget.services.browser_cookies.EMBEDDED_WEB_COOKIE_DB', db_path), \
                 patch('xattendo_widget.services.browser_cookies._firefox_profiles', return_value=[]), \
                 patch('xattendo_widget.services.browser_cookies._chromium_cookie_files', return_value=[]), \
                 patch('urllib.request.build_opener', return_value=_FakeOpener()):
                state = AccountLinker().sync_sync(
                    browser_pref='auto',
                    intra_login='',
                    attendo_token='',
                    intra_cookie='',
                )
            self.assertTrue(state.attendo_linked)
            self.assertIsNone(state.attendo_error)
            self.assertTrue(state.intra_linked)
            self.assertIsNone(state.intra_error)
            self.assertEqual(state.login, 'ael-biss')
            self.assertAlmostEqual(state.intra_today_seconds, 2.5 * 3600.0, places=1)

            # Also works with explicit attendo_token + intra_cookie and NO web_cookies.sqlite
            missing_db = Path(tmp) / 'missing_web_cookies.sqlite'
            with patch('xattendo_widget.services.browser_cookies.EMBEDDED_WEB_COOKIE_DB', missing_db), \
                 patch('xattendo_widget.services.browser_cookies._firefox_profiles', return_value=[]), \
                 patch('xattendo_widget.services.browser_cookies._chromium_cookie_files', return_value=[]), \
                 patch('urllib.request.build_opener', return_value=_FakeOpener()):
                state2 = AccountLinker().sync_sync(
                    browser_pref='auto',
                    intra_login='',
                    attendo_token='manual_tok',
                    intra_cookie='_intra_42_session_production=manual_sess',
                )
            self.assertTrue(state2.attendo_linked)
            self.assertTrue(state2.intra_linked)
            self.assertEqual(state2.login, 'ael-biss')

            # Browser preference 'none' disables external browser readers and clear_embedded_web_cookies deletes db + wal/shm
            self.assertEqual(_browser_order('none'), ())
            self.assertEqual(read_attendo_tokens('none'), [])
            self.assertEqual(read_intra_cookie_jars('none'), [])
            self.assertEqual(UserConfig.from_dict({'browserPreference': 'none'}).browser_preference, 'none')

            wal_path = db_path.with_name(f'{db_path.name}-wal')
            shm_path = db_path.with_name(f'{db_path.name}-shm')
            wal_path.write_text('wal', encoding='utf-8')
            shm_path.write_text('shm', encoding='utf-8')
            clear_embedded_web_cookies(db_path)
            self.assertFalse(db_path.exists())
            self.assertFalse(wal_path.exists())
            self.assertFalse(shm_path.exists())

    def test_system_service_open_url_prefers_gio_and_falls_back(self):
        try:
            from xattendo_widget.services.system_service import SystemService
        except ImportError:
            self.skipTest('PyGObject (gi) not installed')
        url = 'https://github.com/ael-biss/xattendo-widget'
        with patch('xattendo_widget.services.system_service.Gio.AppInfo.launch_default_for_uri', return_value=True) as mock_gio, \
             patch('xattendo_widget.services.system_service.webbrowser.open') as mock_wb, \
             patch('xattendo_widget.services.system_service.subprocess.Popen') as mock_popen:
            SystemService.open_url(url)
            mock_gio.assert_called_once_with(url, None)
            mock_wb.assert_not_called()
            mock_popen.assert_not_called()

        with patch('xattendo_widget.services.system_service.Gio.AppInfo.launch_default_for_uri', side_effect=RuntimeError('no dbus')), \
             patch('xattendo_widget.services.system_service.os.access', side_effect=lambda p, m: p == '/usr/bin/gio'), \
             patch('xattendo_widget.services.system_service.shutil.which', return_value='/usr/bin/gio'), \
             patch('xattendo_widget.services.system_service.subprocess.Popen') as mock_popen:
            SystemService.open_url(url)
            mock_popen.assert_called_once()
            self.assertEqual(mock_popen.call_args[0][0], ['/usr/bin/gio', 'open', url])

    def test_desktop_entry_constants_and_quoting(self):
        self.assertEqual(DESKTOP_APP_ID, 'xattendo-desktop-widget')
        self.assertEqual(APPLICATIONS_DIR, os.path.expanduser('~/.local/share/applications'))
        self.assertEqual(DESKTOP_ENTRY_FILE, os.path.join(APPLICATIONS_DIR, 'xattendo-desktop-widget.desktop'))

        self.assertEqual(quote_desktop_exec_arg('/usr/bin/python3'), '/usr/bin/python3')
        self.assertEqual(quote_desktop_exec_arg('/home/user/my app/run.py'), '"/home/user/my app/run.py"')
        self.assertNotIn("'", quote_desktop_exec_arg('/home/user/my app/run.py'))
        self.assertEqual(quote_desktop_exec_arg(''), '""')
        self.assertEqual(quote_desktop_exec_arg('/path/100%/bin'), '/path/100%%/bin')
        self.assertEqual(quote_desktop_exec_arg('/path/with "q"/$var/`cmd`/\\s'), '"/path/with \\"q\\"/\\$var/\\`cmd\\`/\\\\s"')
        self.assertEqual(quote_desktop_exec_arg("/path/it's & ok"), '"/path/it\'s & ok"')

    def test_resolve_launch_command_bundle_source_and_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Executable standalone .pyz bundle (with spaces in path)
            bundle_dir = os.path.join(tmp, 'my apps')
            os.makedirs(bundle_dir)
            bundle_path = os.path.join(bundle_dir, 'xattendo widget.pyz')
            with zipfile.ZipFile(bundle_path, 'w') as zf:
                zf.writestr('__main__.pyc', b'test')
            os.chmod(bundle_path, 0o755)
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=os.path.join(tmp, 'missing'),
                    repo_dir=bundle_path,
                    argv0=bundle_path,
                    python_executable='/usr/bin/python3',
                ),
                f'"{bundle_path}"',
            )

            # 2. Non-executable .pyz bundle falls back to python3 <bundle>
            os.chmod(bundle_path, 0o644)
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=os.path.join(tmp, 'missing'),
                    repo_dir=bundle_path,
                    argv0=bundle_path,
                    python_executable='/usr/bin/python3',
                ),
                f'/usr/bin/python3 "{bundle_path}"',
            )

            # 3. Installed binary matched via argv0
            bin_path = os.path.join(tmp, 'xattendo-widget')
            with open(bin_path, 'w', encoding='utf-8') as f:
                f.write('#!/usr/bin/env python3\n')
            os.chmod(bin_path, 0o755)
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=bin_path,
                    repo_dir=os.path.join(tmp, 'src'),
                    argv0=bin_path,
                    python_executable='/usr/bin/python3',
                ),
                bin_path,
            )

            # 4. Source checkout with spaces
            src_dir = os.path.join(tmp, 'source checkout')
            os.makedirs(src_dir)
            run_py = os.path.join(src_dir, 'run.py')
            with open(run_py, 'w', encoding='utf-8') as f:
                f.write('#!/usr/bin/env python3\n')
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=os.path.join(tmp, 'missing'),
                    repo_dir=src_dir,
                    argv0=run_py,
                    python_executable='/usr/bin/python3',
                ),
                f'/usr/bin/python3 "{run_py}"',
            )

    def test_build_desktop_entry_and_validate(self):
        content = build_desktop_entry('/home/user/.local/bin/xattendo-widget', '/home/user/.local/share/xattendo-widget/assets/xattendo.svg')
        for expected in (
            '[Desktop Entry]',
            'Type=Application',
            'Version=1.0',
            'Name=Xattendo Desktop Widget',
            'Name[fr]=',
            'Name[ar]=',
            'GenericName=',
            'Comment=',
            'Exec=/home/user/.local/bin/xattendo-widget',
            'Icon=/home/user/.local/share/xattendo-widget/assets/xattendo.svg',
            'Terminal=false',
            'Categories=Utility;Clock;',
            'Keywords=xattendo;',
            'StartupNotify=false',
        ):
            self.assertIn(expected, content)

        fallback = build_desktop_entry('/usr/bin/xattendo-widget', '')
        self.assertIn('Icon=appointment-soon', fallback)

        # Verify install.sh template matches build_desktop_entry output
        install_sh_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'install.sh')
        with open(install_sh_path, 'r', encoding='utf-8') as f:
            install_sh = f.read()
        self.assertIn('APP_DIR="$HOME/.local/share/applications"', install_sh)
        self.assertIn('update-desktop-database', install_sh)

        validator = shutil.which('desktop-file-validate')
        if validator:
            with tempfile.TemporaryDirectory() as tmp:
                desktop_path = os.path.join(tmp, f'{DESKTOP_APP_ID}.desktop')
                with open(desktop_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                res = subprocess.run([validator, desktop_path], capture_output=True, text=True, check=False)
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

    def test_ensure_desktop_entry_atomic_noop_and_resilient(self):
        with tempfile.TemporaryDirectory() as tmp:
            apps_dir = os.path.join(tmp, 'applications')
            desktop_path = os.path.join(apps_dir, f'{DESKTOP_APP_ID}.desktop')

            with patch('xattendo_widget.services.desktop_entry.shutil.which', return_value='/usr/bin/update-desktop-database'), \
                 patch('xattendo_widget.services.desktop_entry.subprocess.run') as mock_run:
                changed = ensure_desktop_entry(
                    desktop_file=desktop_path,
                    exec_cmd='/usr/bin/python3 /opt/xattendo/run.py',
                    icon_path=DEFAULT_ICON_PATH,
                )
                self.assertTrue(changed)
                self.assertTrue(os.path.isfile(desktop_path))
                self.assertEqual(stat.S_IMODE(os.stat(desktop_path).st_mode), 0o644)
                self.assertEqual(os.listdir(apps_dir), [f'{DESKTOP_APP_ID}.desktop'])
                mock_run.assert_called_once()

                # Second call with identical inputs is a no-op
                stat_before = os.stat(desktop_path)
                mock_run.reset_mock()
                changed_again = ensure_desktop_entry(
                    desktop_file=desktop_path,
                    exec_cmd='/usr/bin/python3 /opt/xattendo/run.py',
                    icon_path=DEFAULT_ICON_PATH,
                )
                self.assertFalse(changed_again)
                stat_after = os.stat(desktop_path)
                self.assertEqual(stat_before.st_ino, stat_after.st_ino)
                self.assertEqual(stat_before.st_mtime_ns, stat_after.st_mtime_ns)
                mock_run.assert_not_called()

                # Changed exec_cmd rewrites atomically
                changed_update = ensure_desktop_entry(
                    desktop_file=desktop_path,
                    exec_cmd='/home/user/.local/bin/xattendo-widget',
                    icon_path=DEFAULT_ICON_PATH,
                )
                self.assertTrue(changed_update)
                mock_run.assert_called_once()

            # Missing update-desktop-database succeeds quietly
            with patch('xattendo_widget.services.desktop_entry.shutil.which', return_value=None), \
                 patch('xattendo_widget.services.desktop_entry.subprocess.run') as mock_run:
                self.assertTrue(
                    ensure_desktop_entry(
                        desktop_file=desktop_path,
                        exec_cmd='/usr/bin/other-cmd',
                        icon_path=DEFAULT_ICON_PATH,
                    )
                )
                mock_run.assert_not_called()

            # Exceptions are swallowed and never block startup/shutdown
            with patch('xattendo_widget.services.desktop_entry.os.makedirs', side_effect=PermissionError('read-only')):
                self.assertFalse(
                    ensure_desktop_entry(
                        desktop_file=os.path.join(tmp, 'blocked', f'{DESKTOP_APP_ID}.desktop'),
                        exec_cmd='/usr/bin/cmd',
                        icon_path=DEFAULT_ICON_PATH,
                    )
                )

    def test_desktop_entry_lifecycle_hooks_skip_simulate(self):
        try:
            import run
            from xattendo_widget.ui.pill_window import PillWindow
        except ImportError:
            self.skipTest('PyGObject (gi) not installed')

        with patch('run.ensure_desktop_entry') as mock_ensure, \
             patch('run.ConfigService'), \
             patch('run.SessionTracker'), \
             patch('run.AccountLinker'), \
             patch('run.SystemService'), \
             patch('run.UpdateService'), \
             patch('run.PillWindow'):
            run.AppController(simulate=None)
            mock_ensure.assert_called_once_with()

            mock_ensure.reset_mock()
            run.AppController(simulate='active')
            mock_ensure.assert_not_called()

        class _DummyPill:
            def __init__(self, simulate):
                self.simulate = simulate

        with patch('xattendo_widget.ui.pill_window.ensure_desktop_entry') as mock_ensure, \
             patch('xattendo_widget.ui.pill_window.Gtk.main_quit') as mock_quit:
            PillWindow.quit_app(_DummyPill(simulate=None))
            mock_ensure.assert_called_once_with()
            mock_quit.assert_called_once_with()

            mock_ensure.reset_mock()
            mock_quit.reset_mock()
            PillWindow.quit_app(_DummyPill(simulate='done'))
            mock_ensure.assert_not_called()
            mock_quit.assert_called_once_with()

    def test_manual_daily_target_and_skip_off_days(self):
        local, linked = build_simulated_local_and_linked('active')
        # Set explicit Mon..Sun period starting 2026-11-23 (Mon) to 2026-11-29 (Sun)
        p_start = '2026-11-23'
        p_end = '2026-11-29'
        linked.current_period = AttendancePeriod(
            label='Current period',
            start=p_start,
            end=p_end,
            total=12.0,
            days=[
                AttendanceDay('2026-11-23', 6.0, True),
                AttendanceDay('2026-11-24', 6.0, True),
            ],
        )
        # Today = Wed 2026-11-25. Remaining = 30 - 12 = 18h across Wed..Sun (5 days).
        # Skipping Sat (5) and Sun (6) -> 3 active days left (Wed, Thu, Fri) -> 18h / 3 = 6h/day
        d_skip_wknd = calculate_daily_average_target(
            local,
            linked,
            3.0 * 3600.0,
            today_iso='2026-11-25',
            off_weekdays=[5, 6],
        )
        self.assertFalse(d_skip_wknd.is_off_day)
        self.assertFalse(d_skip_wknd.is_manual_target)
        self.assertEqual(d_skip_wknd.remaining_days, 3)
        self.assertAlmostEqual(d_skip_wknd.daily_target_seconds, 6.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_skip_wknd.fraction, 0.5, places=2)
        self.assertFalse(d_skip_wknd.done)

        # Skipping Thursday as an explicit date too -> only Wed & Fri left -> 18h / 2 = 9h/day
        d_skip_extra = calculate_daily_average_target(
            local,
            linked,
            3.0 * 3600.0,
            today_iso='2026-11-25',
            off_weekdays=[5, 6],
            skipped_dates=['2026-11-26'],
        )
        self.assertEqual(d_skip_extra.remaining_days, 2)
        self.assertAlmostEqual(d_skip_extra.daily_target_seconds, 9.0 * 3600.0, places=1)

        # Today is Saturday (off weekday) -> is_off_day=True, daily_target_seconds=0, done=True
        d_today_off = calculate_daily_average_target(
            local,
            linked,
            1.0 * 3600.0,
            today_iso='2026-11-28',
            off_weekdays=[5, 6],
        )
        self.assertTrue(d_today_off.is_off_day)
        self.assertEqual(d_today_off.daily_target_seconds, 0.0)
        self.assertTrue(d_today_off.done)

        # Manual daily target overrides auto calculation (e.g. 4h 30m = 270m) on active day
        d_manual = calculate_daily_average_target(
            local,
            linked,
            2.25 * 3600.0,
            today_iso='2026-11-25',
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=270,
            off_weekdays=[5, 6],
        )
        self.assertTrue(d_manual.is_manual_target)
        self.assertFalse(d_manual.is_off_day)
        self.assertAlmostEqual(d_manual.daily_target_seconds, 4.5 * 3600.0, places=1)
        self.assertAlmostEqual(d_manual.fraction, 0.5, places=2)
        self.assertFalse(d_manual.done)

        # Per-day manual target override (Wednesday=2 -> 360m = 6h, overrides default 270m)
        d_per_day = calculate_daily_average_target(
            local,
            linked,
            3.0 * 3600.0,
            today_iso='2026-11-25',
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=270,
            manual_daily_targets={2: 360},
            off_weekdays=[5, 6],
        )
        self.assertTrue(d_per_day.is_manual_target)
        self.assertAlmostEqual(d_per_day.daily_target_seconds, 6.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_per_day.fraction, 0.5, places=2)

        # skip_off_days_in_period=False keeps full 5 calendar days (Wed..Sun) -> 18h / 5 = 3.6h/day
        d_no_skip_period = calculate_daily_average_target(
            local,
            linked,
            1.8 * 3600.0,
            today_iso='2026-11-25',
            off_weekdays=[5, 6],
            skip_off_days_in_period=False,
        )
        self.assertEqual(d_no_skip_period.remaining_days, 5)
        self.assertAlmostEqual(d_no_skip_period.daily_target_seconds, 3.6 * 3600.0, places=1)

        # Period skipped indices helper (Mon=0..Sun=6 -> Sat=5, Sun=6, Thu=3)
        self.assertEqual(
            compute_period_skipped_indices(p_start, off_weekdays=[5, 6], skipped_dates=['2026-11-26']),
            {3, 5, 6},
        )

        # Open Attendo period where cp.end is only the last logged day so far (2026-12-03..2026-12-04, today=2026-12-05)
        linked_open = LinkedAccountsState(
            attendo_linked=True,
            target_hours=30.0,
            current_period=AttendancePeriod(
                label='Current period',
                start='2026-12-03',
                end='2026-12-04',
                total=6.167,
                days=[
                    AttendanceDay('2026-12-03', 3.0, True),
                    AttendanceDay('2026-12-04', 3.167, True),
                ],
            ),
        )
        d_open_no_off = calculate_daily_average_target(
            local,
            linked_open,
            0.0,
            today_iso='2026-12-05',
        )
        self.assertEqual(d_open_no_off.remaining_days, 5)
        self.assertAlmostEqual(d_open_no_off.remaining_period_hours, 23.833, places=2)
        self.assertAlmostEqual(d_open_no_off.daily_target_seconds, (23.833 / 5.0) * 3600.0, places=0)

        # Sat (2026-12-05) & Sun (2026-12-06) off -> Sat is off day, 3 working days (Mon, Tue, Wed)
        d_open_sat_off = calculate_daily_average_target(
            local,
            linked_open,
            0.0,
            today_iso='2026-12-05',
            off_weekdays=[5, 6],
            skip_off_days_in_period=True,
        )
        self.assertTrue(d_open_sat_off.is_off_day)
        self.assertEqual(d_open_sat_off.remaining_days, 3)

        # On Mon 2026-12-07 with Wed (2) off -> 4 working days instead of 5
        d_open_mon = calculate_daily_average_target(
            local,
            linked_open,
            0.0,
            today_iso='2026-12-07',
            off_weekdays=[2],
            skip_off_days_in_period=True,
        )
        self.assertFalse(d_open_mon.is_off_day)
        self.assertEqual(d_open_mon.remaining_days, 4)

    def test_new_config_fields_roundtrip_and_clamping(self):
        defaults = UserConfig.from_dict({})
        self.assertFalse(defaults.manual_daily_target_enabled)
        self.assertEqual(defaults.manual_daily_target_minutes, 240)
        self.assertEqual(defaults.manual_daily_targets, {})
        self.assertEqual(defaults.off_weekdays, [])
        self.assertEqual(defaults.skipped_dates, [])
        self.assertTrue(defaults.skip_off_days_in_period)
        self.assertTrue(defaults.silence_idle_on_off_days)
        self.assertEqual(defaults.idle_overlay_size_pct, 100)
        self.assertAlmostEqual(defaults.idle_overlay_pos_x, 0.5, places=2)
        self.assertAlmostEqual(defaults.idle_overlay_pos_y, 0.5, places=2)
        self.assertFalse(defaults.sound_enabled)
        self.assertEqual(defaults.sound_volume, 50)
        self.assertEqual(defaults.sound_preset, 'soft_chime')

        cfg = UserConfig(
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=330,
            manual_daily_targets={2: 360, 4: 240},
            off_weekdays=[6, 5, 5],
            skipped_dates=['2026-11-26'],
            skip_off_days_in_period=False,
            silence_idle_on_off_days=False,
            idle_overlay_size_pct=65,
            idle_overlay_pos_x=0.15,
            idle_overlay_pos_y=0.85,
            sound_enabled=True,
            sound_volume=75,
            sound_preset='double_beep',
        )
        restored = UserConfig.from_dict(cfg.to_dict())
        self.assertTrue(restored.manual_daily_target_enabled)
        self.assertEqual(restored.manual_daily_target_minutes, 330)
        self.assertEqual(restored.manual_daily_targets, {2: 360, 4: 240})
        self.assertEqual(restored.off_weekdays, [5, 6])
        self.assertEqual(restored.skipped_dates, ['2026-11-26'])
        self.assertFalse(restored.skip_off_days_in_period)
        self.assertFalse(restored.silence_idle_on_off_days)
        self.assertEqual(restored.idle_overlay_size_pct, 65)
        self.assertAlmostEqual(restored.idle_overlay_pos_x, 0.15, places=2)
        self.assertAlmostEqual(restored.idle_overlay_pos_y, 0.85, places=2)
        self.assertTrue(restored.sound_enabled)
        self.assertEqual(restored.sound_volume, 75)
        self.assertEqual(restored.sound_preset, 'double_beep')

        clamped = UserConfig.from_dict({
            'manualDailyTargetMinutes': 2,
            'manualDailyTargets': {'2': 2, '9': 300, 'x': 120},
            'offWeekdays': [True, -1, 9, 2, 'x'],
            'skippedDates': ['invalid', '2026-12-01T10:00:00Z'],
            'idleOverlaySizePct': 2,
            'idleOverlayPosX': -2.0,
            'idleOverlayPosY': 4.5,
            'soundVolume': 999,
            'soundPreset': 'invalid_preset',
        })
        self.assertEqual(clamped.manual_daily_target_minutes, 15)
        self.assertEqual(clamped.manual_daily_targets, {2: 15})
        self.assertEqual(clamped.off_weekdays, [2])
        self.assertEqual(clamped.skipped_dates, ['2026-12-01'])
        self.assertEqual(clamped.idle_overlay_size_pct, 10)
        self.assertAlmostEqual(clamped.idle_overlay_pos_x, 0.0, places=2)
        self.assertAlmostEqual(clamped.idle_overlay_pos_y, 1.0, places=2)
        self.assertEqual(clamped.sound_volume, 100)
        self.assertEqual(clamped.sound_preset, 'soft_chime')
        self.assertEqual(UserConfig.from_dict({'idleOverlaySizePct': 250, 'soundVolume': -20}).idle_overlay_size_pct, 100)
        self.assertEqual(UserConfig.from_dict({'soundVolume': -20}).sound_volume, 0)

    def test_overlay_geometry_and_sound_service(self):
        try:
            from xattendo_widget.ui.idle_overlay import compute_overlay_geometry
            from xattendo_widget.ui.styles import APP_CSS
        except ImportError:
            self.skipTest('PyGObject (gi) not installed')

        # Palette check
        css_text = APP_CSS.decode('utf-8')
        for hex_col in ('#ACF0C9', '#FBD876', '#DEEAAA', '#4FB3FF', '#3D9268', '#2A6FA3'):
            self.assertIn(hex_col, css_text)

        # Fullscreen (100%) ignores pos_x/pos_y
        self.assertEqual(compute_overlay_geometry(0, 0, 1920, 1080, 100, 0.0, 0.0), (0, 0, 1920, 1080))
        # Partial centered (50%)
        self.assertEqual(compute_overlay_geometry(100, 50, 1920, 1080, 50, 0.5, 0.5), (580, 320, 960, 540))
        # Partial top-left & bottom-right (50%)
        self.assertEqual(compute_overlay_geometry(100, 50, 1920, 1080, 50, 0.0, 0.0), (100, 50, 960, 540))
        self.assertEqual(compute_overlay_geometry(100, 50, 1920, 1080, 50, 1.0, 1.0), (1060, 590, 960, 540))
        # Clamped minimum (10%)
        self.assertEqual(compute_overlay_geometry(0, 0, 1920, 1080, 1), (864, 486, 192, 108))

        # Sound service disabled by default & volume scaling across all presets
        self.assertEqual(clamp_sound_volume(150), 100)
        self.assertEqual(clamp_sound_volume(-5), 0)
        self.assertEqual(build_alert_wav_bytes(0), b'')
        for preset in ('soft_chime', 'double_beep', 'radar_ping', 'warm_bell'):
            wav_bytes = build_alert_wav_bytes(70, kind=preset)
            self.assertTrue(wav_bytes.startswith(b'RIFF'), f'{preset} did not produce RIFF WAV')
            self.assertGreater(len(wav_bytes), 1000)

        svc = SoundService()
        with patch('xattendo_widget.services.sound_service.threading.Thread') as mock_thread:
            # Disabled by default -> never plays
            self.assertFalse(svc.play_alert(enabled=False, volume=80))
            mock_thread.assert_not_called()
            # Zero volume -> never plays
            self.assertFalse(svc.play_alert(enabled=True, volume=0))
            mock_thread.assert_not_called()
            # Enabled & positive volume -> starts async playback thread
            self.assertTrue(svc.play_alert(enabled=True, volume=60, kind='radar_ping'))
            mock_thread.assert_called_once()

        # Verify sound is pre-lock only (NOT triggered by goal notifications) and silenced on off days
        if os.environ.get('DISPLAY'):
            from run import AppController
            from xattendo_widget.models import DailyTargetProgress
            ctrl = AppController(simulate='active')
            try:
                pill = ctrl.pill
                pill.config_service.config.sound_enabled = True
                pill.config_service.config.sound_volume = 80
                with patch.object(pill.sound_service, 'play_alert') as mock_play:
                    done_prog = DailyTargetProgress(6.0, 2, 3 * 3600.0, 3 * 3600.0, 0.0, 1.0, True)
                    pill._check_notifications(done_prog, 3 * 3600.0, 30 * 3600.0, 30.0, '2026-11-25')
                    mock_play.assert_not_called()

                # Silence idle flash on off days
                pill.config_service.config.idle_flash_enabled = True
                pill.config_service.config.silence_idle_on_off_days = True
                pill.config_service.config.off_weekdays = [campus_today().weekday()]
                with patch.object(pill, '_get_effective_idle_seconds', return_value=999.0):
                    self.assertFalse(pill._should_idle_flash(locked_now=False))
                    pill.config_service.config.silence_idle_on_off_days = False
                    self.assertTrue(pill._should_idle_flash(locked_now=False))

                # Switching Goals mode to Fixed enables manual daily mode
                pill.settings_win._draft_manual_enabled = False
                pill.settings_win._goal_mode_buttons['fixed'].clicked()
                self.assertTrue(pill.settings_win._draft_manual_enabled)

                # IdleFlashOverlay live allocation matches 100% and 50% of primary monitor
                from gi.repository import Gdk as _Gdk, Gtk as _Gtk
                disp = _Gdk.Display.get_default()
                mon = disp.get_primary_monitor() or disp.get_monitor(0) if disp else None
                if mon is not None:
                    geo = mon.get_geometry()
                    pill.idle_overlay.preview('#ef4444', 0.25, duration_ms=400, size_pct=100)
                    for _ in range(10):
                        while _Gtk.events_pending():
                            _Gtk.main_iteration_do(False)
                    self.assertEqual(pill.idle_overlay.get_allocated_width(), geo.width)
                    self.assertEqual(pill.idle_overlay.get_allocated_height(), geo.height)

                    pill.idle_overlay.preview('#ef4444', 0.25, duration_ms=400, size_pct=50, pos_x=0.0, pos_y=0.0)
                    for _ in range(10):
                        while _Gtk.events_pending():
                            _Gtk.main_iteration_do(False)
                    self.assertEqual(pill.idle_overlay.get_allocated_width(), int(round(geo.width * 0.5)))
                    self.assertEqual(pill.idle_overlay.get_allocated_height(), int(round(geo.height * 0.5)))
                    self.assertEqual(pill.idle_overlay.get_position(), (geo.x, geo.y))

                    pill.idle_overlay.preview('#ef4444', 0.25, duration_ms=400, size_pct=50, pos_x=1.0, pos_y=1.0)
                    for _ in range(10):
                        while _Gtk.events_pending():
                            _Gtk.main_iteration_do(False)
                    exp_w = int(round(geo.width * 0.5))
                    exp_h = int(round(geo.height * 0.5))
                    self.assertEqual(pill.idle_overlay.get_position(), (geo.x + geo.width - exp_w, geo.y + geo.height - exp_h))
                    pill.idle_overlay.hide_flash()

                # 5-minute cap on idle trigger spinbuttons
                pill.settings_win.idle_sec_spin.set_value(45)
                pill.settings_win.idle_min_spin.set_value(5)
                self.assertEqual(int(pill.settings_win.idle_sec_spin.get_value()), 0)
                self.assertEqual(int(pill.settings_win.idle_sec_spin.get_adjustment().get_upper()), 0)
                pill.settings_win.idle_min_spin.set_value(4)
                self.assertEqual(int(pill.settings_win.idle_sec_spin.get_adjustment().get_upper()), 59)

                # Overlay position revealer hidden at 100%, revealed at 50%
                pill.settings_win.idle_overlay_size_scale.set_value(100)
                self.assertFalse(pill.settings_win.overlay_position_revealer.get_reveal_child())
                pill.settings_win.idle_overlay_size_scale.set_value(50)
                self.assertTrue(pill.settings_win.overlay_position_revealer.get_reveal_child())
                pill.settings_win._overlay_pos_buttons['top_left'].clicked()
                self.assertAlmostEqual(pill.settings_win._draft_overlay_pos_x, 0.0, places=2)
                self.assertAlmostEqual(pill.settings_win._draft_overlay_pos_y, 0.0, places=2)
                self.assertAlmostEqual(pill.settings_win.overlay_size_preview._pos_x, 0.0, places=2)
                self.assertAlmostEqual(pill.settings_win.overlay_size_preview._pos_y, 0.0, places=2)

                # Alerts master switches reveal/hide dependent cards & sub-controls while preserving settings
                pill.settings_win.idle_overlay_switch.set_active(True)
                pill.settings_win.sound_switch.set_active(True)
                self.assertTrue(pill.settings_win.sound_controls_revealer.get_reveal_child())
                self.assertFalse(pill.settings_win.sound_hint_lbl.get_visible())

                pill.settings_win.idle_flash_switch.set_active(True)
                self.assertTrue(pill.settings_win.idle_flash_revealer.get_reveal_child())
                self.assertTrue(pill.settings_win.alerts_dependents_revealer.get_reveal_child())
                self.assertFalse(pill.settings_win.idle_flash_off_hint_lbl.get_visible())

                pill.settings_win.idle_flash_switch.set_active(False)
                self.assertFalse(pill.settings_win.idle_flash_revealer.get_reveal_child())
                self.assertFalse(pill.settings_win.alerts_dependents_revealer.get_reveal_child())
                self.assertTrue(pill.settings_win.idle_flash_off_hint_lbl.get_visible())

                pill.settings_win.idle_flash_switch.set_active(True)
                self.assertTrue(pill.settings_win.alerts_dependents_revealer.get_reveal_child())
                self.assertTrue(pill.settings_win.idle_overlay_switch.get_active())
                self.assertTrue(pill.settings_win.sound_switch.get_active())

                pill.settings_win.sound_switch.set_active(False)
                self.assertFalse(pill.settings_win.sound_controls_revealer.get_reveal_child())
                self.assertTrue(pill.settings_win.sound_hint_lbl.get_visible())
            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()

    def test_auto_rebalance_and_off_day_limits(self):
        # 1. Physical 24h/day minimum working days and max weekly off days
        self.assertEqual(min_working_days_for_hours(0.0), 0)
        self.assertEqual(min_working_days_for_hours(24.0), 1)
        self.assertEqual(min_working_days_for_hours(30.0), 2)
        self.assertEqual(min_working_days_for_hours(50.0), 3)
        self.assertEqual(max_weekly_off_days(24.0), 5)  # 30h hard floor -> min 2 working days -> max 5 off days
        self.assertEqual(max_weekly_off_days(30.0), 5)
        self.assertEqual(max_weekly_off_days(50.0), 4)

        # 2. UserConfig clamps 7 weekly off days down to 5 for 30h target
        clamped_cfg = UserConfig.from_dict({'periodTargetHours': 30.0, 'offWeekdays': [0, 1, 2, 3, 4, 5, 6]})
        self.assertEqual(clamped_cfg.off_weekdays, [0, 1, 2, 3, 4])
        self.assertEqual(clamped_cfg.to_dict()['offWeekdays'], [0, 1, 2, 3, 4])

        # 3. Auto-rebalance around pinned custom days (30h across Mon-Fri, Sat/Sun off)
        local, linked = build_simulated_local_and_linked('active')
        linked.target_hours = 30.0
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-11-23',
            end='2026-11-29',
            total=0.0,
            days=[],
        )
        # Mon(0)=8h (480m), Tue(1)=8h (480m) pinned -> 30 - 16 = 14h across Wed/Thu/Fri (4h 40m/day)
        plan = compute_auto_daily_plan(
            local,
            linked,
            today_iso='2026-11-23',
            off_weekdays=[5, 6],
            manual_daily_targets={0: 480, 1: 480},
        )
        self.assertEqual(plan.working_days, 5)
        self.assertEqual(plan.pinned_weekdays, (0, 1))
        self.assertAlmostEqual(plan.pinned_remaining_hours, 16.0, places=2)
        self.assertEqual(plan.unpinned_remaining_days, 3)
        self.assertAlmostEqual(plan.auto_remaining_hours, 14.0, places=2)
        self.assertAlmostEqual(plan.auto_per_day_hours, 14.0 / 3.0, places=3)
        self.assertFalse(plan.exceeds_24h)

        d_mon = calculate_daily_average_target(
            local,
            linked,
            0.0,
            today_iso='2026-11-23',
            off_weekdays=[5, 6],
            manual_daily_targets={0: 480, 1: 480},
        )
        self.assertTrue(d_mon.is_manual_target)
        self.assertAlmostEqual(d_mon.daily_target_seconds, 8.0 * 3600.0, places=1)

        # Unpinned Monday when Tue & Wed are pinned to 8h each -> 14h / 3 = 4h 40m
        d_unpinned_mon = calculate_daily_average_target(
            local,
            linked,
            0.0,
            today_iso='2026-11-23',
            off_weekdays=[5, 6],
            manual_daily_targets={1: 480, 2: 480},
        )
        self.assertFalse(d_unpinned_mon.is_manual_target)
        self.assertAlmostEqual(d_unpinned_mon.daily_target_seconds, (14.0 / 3.0) * 3600.0, places=1)

        # 4. Mid-period: past Mon override is ignored; remaining Wed=8h reduces Thu & Fri
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-11-23',
            end='2026-11-29',
            total=12.0,
            days=[
                AttendanceDay('2026-11-23', 6.0, True),
                AttendanceDay('2026-11-24', 6.0, True),
            ],
        )
        plan_mid = compute_auto_daily_plan(
            local,
            linked,
            today_iso='2026-11-25',
            off_weekdays=[5, 6],
            manual_daily_targets={0: 480, 2: 480},
        )
        self.assertEqual(plan_mid.working_days, 3)
        self.assertEqual(plan_mid.pinned_weekdays, (2,))
        self.assertAlmostEqual(plan_mid.auto_remaining_hours, 10.0, places=2)
        self.assertAlmostEqual(plan_mid.auto_per_day_hours, 5.0, places=2)

        # 5. Over-covered pinned days (Thu=10h, Fri=10h >= 18h) -> Wed unpinned needs 0h (done=True)
        d_over = calculate_daily_average_target(
            local,
            linked,
            0.0,
            today_iso='2026-11-25',
            off_weekdays=[5, 6],
            manual_daily_targets={3: 600, 4: 600},
        )
        self.assertEqual(d_over.daily_target_seconds, 0.0)
        self.assertTrue(d_over.done)
        self.assertEqual(d_over.fraction, 1.0)

        # 6. exceeds_24h flag when pinned low hours push remaining day > 24h (26h left, Wed=1h, Thu=1h -> Fri=24h? No, 28h left -> Fri=26h)
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-11-23',
            end='2026-11-29',
            total=2.0,
            days=[
                AttendanceDay('2026-11-23', 1.0, True),
                AttendanceDay('2026-11-24', 1.0, True),
            ],
        )
        plan_over24 = compute_auto_daily_plan(
            local,
            linked,
            today_iso='2026-11-25',
            off_weekdays=[5, 6],
            manual_daily_targets={2: 60, 3: 60},
        )
        self.assertTrue(plan_over24.exceeds_24h)

        # 7. can_add_off_day blocks 6th weekly off day and impossible one-off skipped dates
        ok_5, reason_5, _, _ = can_add_off_day(
            local,
            linked,
            today_iso='2026-11-25',
            off_weekdays=[0, 1, 5, 6],
            add_weekday=4,
        )
        self.assertTrue(ok_5)
        self.assertEqual(reason_5, '')

        ok_6, reason_6, min_d6, _ = can_add_off_day(
            local,
            linked,
            today_iso='2026-11-25',
            off_weekdays=[0, 1, 2, 5, 6],
            add_weekday=3,
        )
        self.assertFalse(ok_6)
        self.assertEqual(reason_6, 'weekly_limit')
        self.assertEqual(min_d6, 2)

        # 18h remaining across Wed..Fri; skipping Sat/Sun leaves 3 days. Adding 2 more skipped days leaves 1 day (< 1 day? 18h <= 24h so 1 day OK),
        # but if 26h remain (e.g. 2 days min), skipping down to 1 day is blocked with period_limit
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-11-23',
            end='2026-11-29',
            total=4.0,
            days=[
                AttendanceDay('2026-11-23', 2.0, True),
                AttendanceDay('2026-11-24', 2.0, True),
            ],
        )
        ok_p, reason_p, min_dp, _ = can_add_off_day(
            local,
            linked,
            today_iso='2026-11-25',
            off_weekdays=[5, 6],
            skipped_dates=['2026-11-26'],
            add_skipped_date='2026-11-27',
        )
        self.assertFalse(ok_p)
        self.assertEqual(reason_p, 'period_limit')
        self.assertEqual(min_dp, 2)

        # 7b. Set today's target -> switch to Auto -> next-day shortfall/surplus recalculates
        linked.target_hours = 30.0
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-12-10',
            end='2026-12-16',
            total=0.0,
            days=[],
        )
        plan_thu = compute_auto_daily_plan(
            local,
            linked,
            today_iso='2026-12-10',
            off_weekdays=[4],
            manual_daily_targets={3: 345},
        )
        self.assertEqual(plan_thu.working_days, 6)
        self.assertEqual(plan_thu.pinned_weekdays, (3,))
        self.assertEqual(plan_thu.unpinned_remaining_days, 5)
        self.assertAlmostEqual(plan_thu.auto_per_day_hours, 4.85, places=3)
        d_thu = calculate_daily_average_target(
            local,
            linked,
            0.0,
            today_iso='2026-12-10',
            off_weekdays=[4],
            manual_daily_targets={3: 345},
        )
        self.assertTrue(d_thu.is_manual_target)
        self.assertAlmostEqual(d_thu.daily_target_seconds, 345 * 60.0, places=1)

        # Day 3 (Sat 2026-12-12, after Fri off): 1 counted day (Thu 10) -> 6 remaining slots (Sat 12..Thu 17)
        # Thu missed target (only 2.0h logged) -> 28h / 6 = 4.667h; date-scoped override on Dec 10 does not leak to Dec 17
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-12-10',
            end='2026-12-16',
            total=2.0,
            days=[AttendanceDay('2026-12-10', 2.0, True)],
        )
        plan_sat_miss = compute_auto_daily_plan(
            local,
            linked,
            today_iso='2026-12-12',
            off_weekdays=[4],
            date_daily_targets={'2026-12-10': 345},
        )
        self.assertEqual(plan_sat_miss.working_days, 6)
        self.assertEqual(len(plan_sat_miss.working_dates), 6)
        self.assertEqual(plan_sat_miss.pinned_weekdays, ())
        self.assertAlmostEqual(plan_sat_miss.remaining_period_hours, 28.0, places=2)
        self.assertAlmostEqual(plan_sat_miss.auto_per_day_hours, 28.0 / 6.0, places=3)
        d_sat_miss = calculate_daily_average_target(
            local,
            linked,
            0.0,
            today_iso='2026-12-12',
            off_weekdays=[4],
            date_daily_targets={'2026-12-10': 345},
        )
        self.assertFalse(d_sat_miss.is_manual_target)
        self.assertAlmostEqual(d_sat_miss.daily_target_seconds, (28.0 / 6.0) * 3600.0, places=1)

        # Day 3 (Sat 2026-12-12): Thu exceeded target (8.0h logged) -> 22h / 6 = 3.667h
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-12-10',
            end='2026-12-16',
            total=8.0,
            days=[AttendanceDay('2026-12-10', 8.0, True)],
        )
        plan_sat_over = compute_auto_daily_plan(
            local,
            linked,
            today_iso='2026-12-12',
            off_weekdays=[4],
            date_daily_targets={'2026-12-10': 345},
        )
        self.assertAlmostEqual(plan_sat_over.remaining_period_hours, 22.0, places=2)
        self.assertAlmostEqual(plan_sat_over.auto_per_day_hours, 22.0 / 6.0, places=3)

        # 8. GTK UI tests for Auto-rebalance and Off-days limit
        if os.environ.get('DISPLAY'):
            from run import AppController
            ctrl = AppController(simulate='active')
            try:
                pill = ctrl.pill
                sw = pill.settings_win
                # Set deterministic period: 30h across Mon-Fri (Sat/Sun off)
                linked_ui = LinkedAccountsState(
                    attendo_linked=True,
                    target_hours=30.0,
                    current_period=AttendancePeriod(
                        label='Current period',
                        start='2026-11-23',
                        end='2026-11-29',
                        total=0.0,
                        days=[],
                    ),
                )
                with patch('xattendo_widget.core.calculator.campus_today', return_value=datetime.date(2026, 11, 23)):
                    sw.open_window(linked_ui, local)
                    sw._draft_off_weekdays = {5, 6}
                    sw._draft_skipped_dates = []
                    sw._draft_unskipped_dates = []
                    sw._draft_date_targets = {'2026-11-23': 480, '2026-11-24': 480}
                    sw._draft_day_targets = {}
                    sw._draft_manual_enabled = True
                    sw._refresh_goals_ui()

                    # Clicking Reset to auto keeps Mon/Tue=8h and recalculates Wed/Thu/Fri to 4h 40m
                    sw.reset_all_auto_btn.clicked()
                    self.assertFalse(sw._draft_manual_enabled)
                    self.assertEqual(sw._draft_date_targets, {'2026-11-23': 480, '2026-11-24': 480})
                    self.assertEqual(sw._goal_slot_tiles[0][2].get_text(), '8h 00')
                    self.assertEqual(sw._goal_slot_tiles[2][2].get_text(), '4h 40')

                    # Clicking day tile opens day editor; clicking same tile again closes it
                    self.assertIsNone(sw._selected_goal_date)
                    self.assertFalse(sw.day_editor_revealer.get_reveal_child())
                    sw._select_goal_slot(2)
                    self.assertEqual(sw._selected_goal_date, '2026-11-25')
                    self.assertTrue(sw.day_editor_revealer.get_reveal_child())
                    sw.day_target_stepper.plus_btn.clicked()
                    self.assertFalse(sw._draft_manual_enabled)
                    self.assertIn('2026-11-25', sw._draft_date_targets)
                    sw._select_goal_slot(2)
                    self.assertIsNone(sw._selected_goal_date)
                    self.assertFalse(sw.day_editor_revealer.get_reveal_child())

                    # When ALL remaining working days are overridden, clicking Reset to auto clears overrides
                    sw._draft_date_targets = {
                        '2026-11-23': 360,
                        '2026-11-24': 360,
                        '2026-11-25': 360,
                        '2026-11-26': 360,
                        '2026-11-27': 360,
                    }
                    sw._draft_manual_enabled = True
                    sw._refresh_goals_ui()
                    sw.reset_all_auto_btn.clicked()
                    self.assertEqual(sw._draft_date_targets, {})
                    self.assertEqual(sw._goal_slot_tiles[0][2].get_text(), '6h 00')

                    # Turning 5 days off leaves 2 working days -> 6th day off switch is blocked
                    sw._draft_off_weekdays = {0, 1, 2, 5, 6}
                    sw._select_goal_slot(3)
                    sw._refresh_goals_ui()
                    self.assertFalse(sw.day_off_switch.get_sensitive())
                    self.assertTrue(sw.goals_limit_lbl.get_visible())
                    self.assertEqual(len(sw._draft_off_weekdays), 5)
                    sw.close_window()
            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()

    def test_goals_tab_30h_floor_bonus_days_surplus_and_validation(self):
        # 1. 30h hard floor & personal target > 30h honored everywhere
        self.assertEqual(resolve_effective_period_target(10.0, None), (30.0, 30.0))
        self.assertEqual(resolve_effective_period_target(40.0, None), (40.0, 30.0))
        clamped_cfg = UserConfig.from_dict({
            'periodTargetHours': 10.0,
            'dateDailyTargets': {'2026-12-10': 600, 'bad': 120},
            'unskippedDates': ['2026-12-13T10:00:00Z', 'invalid'],
        })
        self.assertEqual(clamped_cfg.period_target_hours, 30.0)
        self.assertEqual(clamped_cfg.date_daily_targets, {'2026-12-10': 600})
        self.assertEqual(clamped_cfg.unskipped_dates, ['2026-12-13'])

        local, linked = build_simulated_local_and_linked('active')
        linked.target_hours = 30.0
        # 2. Past counted days locked, uncounted ("didn't eat") bonus day adds hours without consuming 7 counted days
        # Mon Nov 23 (6h, counted), Tue Nov 24 (4h, NOT counted bonus), Wed Nov 25 (6h, counted)
        # Today = Thu Nov 26. Counted so far = 2/7 -> 5 slots left (Thu Nov 26 .. Mon Nov 30; note Mon Nov 30 repeats Mon!)
        linked.current_period = AttendancePeriod(
            label='Current period',
            start='2026-11-23',
            end='2026-11-29',
            total=16.0,
            days=[
                AttendanceDay('2026-11-23', 6.0, True),
                AttendanceDay('2026-11-24', 4.0, False),
                AttendanceDay('2026-11-25', 6.0, True),
            ],
        )
        # Personal target = 35h; achieved prior = 16h (12h counted + 4h bonus); remaining = 19h across 5 slots (Thu..Mon)
        # Pin Thu Nov 26 = 10h (600m) -> remaining 9h across 4 future slots = 2.25h/day
        plan = compute_period_goals_plan(
            local,
            linked,
            today_net_sec=0.0,
            fallback_target_hours=35.0,
            today_iso='2026-11-26',
            date_daily_targets={'2026-11-26': 600},
        )
        self.assertEqual(plan.attendo_min_hours, 30.0)
        self.assertEqual(plan.target_hours, 35.0)
        self.assertAlmostEqual(plan.achieved_prior_hours, 16.0, places=2)
        self.assertEqual(len(plan.bonus_days), 1)
        self.assertEqual(plan.bonus_days[0].date, '2026-11-24')
        self.assertAlmostEqual(plan.bonus_days[0].hours, 4.0, places=2)
        self.assertEqual(plan.counted_days_so_far, 2)
        self.assertEqual(len(plan.slots), 7)
        self.assertEqual(plan.slots[0].status, 'past_done')
        self.assertFalse(plan.slots[0].is_editable)
        self.assertFalse(plan.slots[0].can_toggle_off)
        self.assertEqual(plan.slots[1].status, 'past_done')
        self.assertEqual(plan.slots[2].date, '2026-11-26')
        self.assertEqual(plan.slots[2].status, 'today')
        self.assertAlmostEqual(plan.today_target_hours, 10.0, places=2)
        # Mon Nov 30 (slot 6) is NOT confused with past Mon Nov 23 and gets auto 2.25h
        self.assertEqual(plan.slots[6].date, '2026-11-30')
        self.assertAlmostEqual(plan.slots[6].target_hours, 2.25, places=2)
        self.assertTrue(plan.is_valid)

        # 3. Live today surplus reduces future days while keeping today's target stable
        plan_surplus = compute_period_goals_plan(
            local,
            linked,
            today_net_sec=12.0 * 3600.0,  # 2h surplus over 10h today target
            fallback_target_hours=35.0,
            today_iso='2026-11-26',
            date_daily_targets={'2026-11-26': 600},
        )
        self.assertAlmostEqual(plan_surplus.today_target_hours, 10.0, places=2)
        self.assertAlmostEqual(plan_surplus.today_surplus_hours, 2.0, places=2)
        self.assertAlmostEqual(plan_surplus.auto_per_day_hours, 7.0 / 4.0, places=2)

        # 4. Fixed mode shortfall (< 30h planned) is invalid and blocks off-day removal
        plan_short = compute_period_goals_plan(
            local,
            linked,
            today_net_sec=0.0,
            fallback_target_hours=30.0,
            today_iso='2026-11-26',
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=120,  # 5 * 2h = 10h + 16h prior = 26h < 30h
        )
        self.assertFalse(plan_short.is_valid)
        self.assertEqual(plan_short.invalid_reason, 'shortfall')
        self.assertAlmostEqual(plan_short.shortfall_hours, 4.0, places=2)

        ok_short, reason_short, _, _ = can_add_off_day(
            local,
            linked,
            today_iso='2026-11-26',
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=180,  # 5 * 3h = 15h + 16h = 31h (ok), removing 1 day -> 28h < 30h
            add_skipped_date='2026-11-27',
        )
        self.assertFalse(ok_short)
        self.assertEqual(reason_short, 'shortfall_limit')

        # 5. unskipped_dates overrides recurring off_weekdays for a single date
        plan_unskip = compute_period_goals_plan(
            local,
            linked,
            today_net_sec=0.0,
            fallback_target_hours=30.0,
            today_iso='2026-11-26',
            off_weekdays=[5, 6],  # Sat, Sun off
            unskipped_dates=['2026-11-28'],  # Work this Saturday only
        )
        sat_slot = next(s for s in plan_unskip.slots if s.date == '2026-11-28')
        self.assertFalse(sat_slot.is_off)

        # 6. GTK UI: past tile is read-only, shortfall disables Save button
        if os.environ.get('DISPLAY'):
            from run import AppController
            ctrl = AppController(simulate='active')
            try:
                pill = ctrl.pill
                sw = pill.settings_win
                with patch('xattendo_widget.core.calculator.campus_today', return_value=datetime.date(2026, 11, 26)):
                    sw.open_window(linked, local)
                    sw._draft_off_weekdays = set()
                    sw._draft_skipped_dates = []
                    sw._draft_unskipped_dates = []
                    sw._draft_date_targets = {}
                    sw._refresh_goals_ui()
                    self.assertTrue(sw.goals_bonus_box.get_visible())
                    self.assertTrue(sw.goals_bonus_title_lbl.get_visible())
                    self.assertTrue(sw.save_btn.get_sensitive())
                    self.assertIn('Attendo min', sw.attendo_min_badge.get_text())
                    self.assertEqual(sw.goals_status_pill.get_text(), 'Plan meets target ✓')
                    self.assertFalse(sw.goals_error_box.get_visible())

                    # Selecting past counted tile shows read-only notice and hides editable controls
                    sw._select_goal_slot(0)
                    self.assertTrue(sw.day_editor_revealer.get_reveal_child())
                    self.assertTrue(sw.day_editor_readonly_lbl.get_visible())
                    self.assertFalse(sw.day_editor_controls_box.get_visible())

                    # Pinning an upcoming tile applies .pinned class and shows rebalance banner
                    sw._select_goal_slot(3)
                    self.assertTrue(sw.day_target_stepper.get_visible())
                    self.assertTrue(sw.day_off_switch.get_visible())
                    sw.day_target_stepper.plus_btn.clicked()
                    self.assertTrue(sw._goal_slot_tiles[3][0].get_style_context().has_class('pinned'))
                    self.assertTrue(sw.day_rebalance_banner.get_visible())
                    self.assertIn('rebalance', sw.day_rebalance_banner.get_text())

                    # Switching to Fixed 2h/day triggers shortfall, shows error box, and disables Save
                    sw._draft_default_target_min = 120
                    sw._goal_mode_buttons['fixed'].clicked()
                    self.assertFalse(sw.save_btn.get_sensitive())
                    self.assertEqual(sw.save_btn.get_label(), 'Save (fix plan first)')
                    self.assertTrue(sw.goals_error_box.get_visible())
                    self.assertTrue(sw.goals_error_lbl.get_visible())
                    self.assertIn('Plan short by', sw.goals_status_pill.get_text())
                    sw.close_window()
            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()

    def test_update_redirect_and_sse_push_helpers(self):
        self.assertEqual(
            extract_github_repo_slug('https://github.com/ael-biss/xattendo-widget/releases/latest'),
            'ael-biss/xattendo-widget',
        )
        self.assertEqual(
            extract_github_repo_slug('https://api.github.com/repos/ael-biss/xattendo-widget/releases/latest/'),
            'ael-biss/xattendo-widget',
        )
        self.assertIsNone(extract_github_repo_slug('https://example.com/version.json'))

        self.assertEqual(
            parse_github_release_tag_from_location('https://github.com/ael-biss/xattendo-widget/releases/tag/v1.3.0'),
            'v1.3.0',
        )
        self.assertEqual(
            parse_github_release_tag_from_location('/ael-biss/xattendo-widget/releases/tag/v1.2.1%2B1/'),
            'v1.2.1+1',
        )
        self.assertIsNone(parse_github_release_tag_from_location('https://github.com/ael-biss/xattendo-widget/releases'))

        self.assertFalse(should_trigger_update_from_sse('open', '{"event":"open"}', '1.2.0'))
        self.assertFalse(should_trigger_update_from_sse('keepalive', '{"event":"keepalive"}', '1.2.0'))
        self.assertFalse(should_trigger_update_from_sse('message', '', '1.2.0'))
        self.assertFalse(
            should_trigger_update_from_sse('message', '{"event":"message","message":"v1.2.0"}', '1.2.0')
        )
        self.assertTrue(
            should_trigger_update_from_sse('message', '{"event":"message","message":"v1.3.0"}', '1.2.0')
        )
        self.assertTrue(should_trigger_update_from_sse('message', 'New release published!', '1.2.0'))
        self.assertFalse(should_trigger_update_from_sse('message', 'v1.1.0', '1.2.0'))
        self.assertTrue(should_trigger_update_from_sse('message', 'v1.2.1', '1.2.0'))

    def test_update_redirect_fetch_and_sse_stream(self):
        svc = UpdateService(
            manifest_url='https://github.com/ael-biss/xattendo-widget/releases/latest',
            sse_url='https://ntfy.sh/test-topic/sse',
            sse_cooldown_seconds=60.0,
        )

        # 1. Same version returns UpdateInfo without touching api.github.com
        class _FakeOpenerSame:
            def open(self, _req, timeout=10):
                raise urllib.error.HTTPError(
                    'https://github.com/ael-biss/xattendo-widget/releases/latest',
                    302,
                    'Found',
                    {'Location': 'https://github.com/ael-biss/xattendo-widget/releases/tag/v1.2.0'},
                    None,
                )

        with patch('urllib.request.build_opener', return_value=_FakeOpenerSame()), \
             patch('urllib.request.urlopen', side_effect=AssertionError('API should not be called')):
            info = svc._fetch_github_redirect_info('ael-biss/xattendo-widget', local_version='1.2.0')
        self.assertIsNotNone(info)
        self.assertEqual(info.version, 'v1.2.0')

        # 2. Newer version with rate-limited API (403) falls back cleanly to deterministic .pyz URL
        class _FakeOpenerNew:
            def open(self, _req, timeout=10):
                raise urllib.error.HTTPError(
                    'https://github.com/ael-biss/xattendo-widget/releases/latest',
                    302,
                    'Found',
                    {'Location': 'https://github.com/ael-biss/xattendo-widget/releases/tag/v1.3.0'},
                    None,
                )

        with patch('urllib.request.build_opener', return_value=_FakeOpenerNew()), \
             patch('urllib.request.urlopen', side_effect=urllib.error.HTTPError('url', 403, 'Rate limit', {}, None)):
            info = svc._fetch_github_redirect_info('ael-biss/xattendo-widget', local_version='1.2.0')
        self.assertIsNotNone(info)
        self.assertEqual(info.version, 'v1.3.0')
        self.assertEqual(
            info.download_url,
            'https://github.com/ael-biss/xattendo-widget/releases/download/v1.3.0/xattendo-widget.pyz',
        )
        self.assertTrue(info.mandatory)

        # 3. Newer version with API enrichment parses [optional] and notes
        class _FakeApiResp:
            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

            def read(self):
                return json.dumps({
                    'tag_name': 'v1.3.1',
                    'body': '[optional] Faster SSE updates',
                    'assets': [{'name': 'xattendo-widget.pyz', 'browser_download_url': 'https://example.com/1.3.1.pyz'}],
                }).encode('utf-8')

        with patch('urllib.request.build_opener', return_value=_FakeOpenerNew()), \
             patch('urllib.request.urlopen', return_value=_FakeApiResp()):
            info = svc._fetch_github_redirect_info('ael-biss/xattendo-widget', local_version='1.2.0')
        self.assertIsNotNone(info)
        self.assertEqual(info.version, 'v1.3.1')
        self.assertEqual(info.download_url, 'https://example.com/1.3.1.pyz')
        self.assertFalse(info.mandatory)
        self.assertIn('Faster SSE updates', info.notes)

        # 4. SSE stream triggers check_async once for two rapid newer messages (cooldown blocks spam)
        stream = io.BytesIO(
            b'event: open\n'
            b'data: {"event":"open"}\n\n'
            b'event: keepalive\n'
            b'data: {"event":"keepalive"}\n\n'
            b'event: message\n'
            b'data: {"event":"message","message":"v1.3.0"}\n\n'
            b'event: message\n'
            b'data: {"event":"message","message":"v1.3.1"}\n\n'
        )
        calls = []
        with patch('xattendo_widget.services.update_service.time.monotonic', side_effect=[10.0, 11.0]), \
             patch.object(svc, 'check_async', side_effect=lambda cb: calls.append(cb)):
            saw_valid = svc._consume_sse_stream(stream, lambda *_a: None, current_version='1.2.0')
        self.assertTrue(saw_valid)
        self.assertEqual(len(calls), 1)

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
