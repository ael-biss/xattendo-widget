"""GTK smoke tests for PillWindow, PopupWindow, and SettingsPanel."""

import os
import unittest
from unittest.mock import patch

from xattendo_widget.constants import GITHUB_REPO_URL


class TestUiPopupSmoke(unittest.TestCase):
    def test_gtk_popup_and_settings_smoke(self):
        if not os.environ.get("DISPLAY"):
            self.skipTest("No DISPLAY available")
        from run import AppController
        from xattendo_widget import __version__, is_dev_version
        from xattendo_widget.ui.styles import install_css

        install_css()
        from xattendo_widget.ui.ring_widget import HeaderIcon

        for mode, expect_done in (("active", False), ("done", True)):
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
                cfg.pill_display_mode = "time"
                cfg.show_daily_finish_on_pill = True
                cfg.show_locked_time = True
                pill._on_tick()
                self.assertFalse(hasattr(pill.popup_win, "version_lbl"))
                if is_dev_version(__version__):
                    self.assertIsNotNone(pill.dev_badge)
                    self.assertEqual(pill.dev_badge.get_text(), "DEV")
                    self.assertIsNotNone(pill.popup_win.dev_badge)
                    self.assertEqual(pill.popup_win.dev_badge.get_text(), "DEV")
                else:
                    self.assertIsNone(pill.dev_badge)
                    self.assertIsNone(pill.popup_win.dev_badge)
                self.assertNotIn("c21", pill.popup_win.sub_lbl.get_text())
                self.assertIsInstance(pill.popup_win.pin_icon, HeaderIcon)
                self.assertIsInstance(pill.popup_win.refresh_icon, HeaderIcon)
                self.assertIsInstance(pill.popup_win.settings_icon, HeaderIcon)
                self.assertEqual(pill.name_lbl.get_visible(), expect_done)
                self.assertEqual(
                    pill.ring_widget._state, "done" if expect_done else "active"
                )
                if mode == "active":
                    self.assertTrue(pill.eta_lbl.get_visible())
                    self.assertTrue(pill.eta_lbl.get_text().startswith("→ "))
                pill.popup_win.toggle_near(pill, pill.local_snapshot, pill.linked_state)
                self.assertTrue(pill.popup_win.get_visible())
                self.assertFalse(hasattr(pill.popup_win, "nav_sessions_btn"))
                self.assertIsNone(pill.popup_win.stack.get_child_by_name("sessions"))
                self.assertTrue(len(pill.popup_win.today_date_lbl.get_text()) > 3)
                self.assertIn("of 7", pill.popup_win.today_day_pill.get_text())
                self.assertIsNotNone(pill.popup_win.days_bar._current_day)
                self.assertGreaterEqual(pill.popup_win.days_bar._current_day, 1)
                self.assertLessEqual(pill.popup_win.days_bar._current_day, 7)
                self.assertFalse(pill.popup_win.days_bar._show_labels)
                if mode == "active":
                    # Peek animation starts on open and is cancelled on hover
                    self.assertIsNotNone(pill.popup_win._peek_source_id)
                    self.assertTrue(
                        pill.popup_win._card_boxes["today"]
                        .get_style_context()
                        .has_class("peek")
                    )
                    self.assertGreater(pill.popup_win.daily_progress._peek_alpha, 0.0)

                    # Default state (no hover)
                    self.assertIn("%", pill.popup_win.today_right_lbl.get_text())
                    self.assertFalse(pill.popup_win.today_hover_badge.get_visible())
                    self.assertTrue(pill.popup_win.today_locked_badge.get_visible())
                    self.assertIn("Locked", pill.popup_win.today_locked_lbl.get_text())
                    self.assertFalse(pill.popup_win.daily_progress._hovered)
                    self.assertIn("%", pill.popup_win.period_right_lbl.get_text())
                    self.assertFalse(pill.popup_win.period_hover_badge.get_visible())
                    self.assertFalse(pill.popup_win.period_progress._hovered)
                    self.assertIn(
                        "of 7 days", pill.popup_win.attendo_days_lbl.get_text()
                    )

                    # Hover states
                    pill.popup_win.set_card_hovered("today", True)
                    self.assertIsNone(pill.popup_win._peek_source_id)
                    self.assertFalse(
                        pill.popup_win._card_boxes["today"]
                        .get_style_context()
                        .has_class("peek")
                    )
                    self.assertEqual(pill.popup_win.daily_progress._peek_alpha, 0.0)
                    self.assertTrue(pill.popup_win.daily_progress._hovered)
                    self.assertIn("live", pill.popup_win.today_right_lbl.get_text())
                    self.assertIn("left", pill.popup_win.today_bottom_lbl.get_text())
                    self.assertFalse(pill.popup_win.today_locked_badge.get_visible())
                    self.assertTrue(pill.popup_win.today_hover_badge.get_visible())
                    self.assertIn(
                        "Done at", pill.popup_win.today_hover_badge.get_text()
                    )

                    pill.popup_win.set_card_hovered("period", True)
                    self.assertTrue(pill.popup_win.period_progress._hovered)
                    self.assertIn(
                        "days left", pill.popup_win.period_right_lbl.get_text()
                    )
                    self.assertIn("left", pill.popup_win.period_bottom_lbl.get_text())
                    self.assertTrue(pill.popup_win.period_hover_badge.get_visible())
                    self.assertIn("/ day", pill.popup_win.period_hover_badge.get_text())

                    pill.popup_win.set_card_hovered("attendo", True)
                    self.assertTrue(pill.popup_win.days_bar._show_labels)
                    self.assertEqual(len(pill.popup_win.days_bar._day_hours), 7)
                    self.assertFalse(pill.popup_win.attendo_days_lbl.get_visible())
                    pill.popup_win.days_bar.set_hovered_index(0)
                    pill.popup_win._render_attendo_card()
                    self.assertTrue(pill.popup_win.attendo_days_lbl.get_visible())
                    self.assertIn("6h", pill.popup_win.attendo_days_lbl.get_text())
                    pill.popup_win.days_bar.set_hovered_index(None)

                    # Gapped Attendo period (Dec 11-13, skip 14-18, Dec 19 0h counted, today Dec 20)
                    import datetime
                    from xattendo_widget.models import (
                        AttendanceDay,
                        AttendancePeriod,
                        LinkedAccountsState,
                    )

                    orig_local = pill.local_snapshot
                    orig_linked = pill.linked_state
                    try:
                        dec20_ts = datetime.datetime(
                            2026, 12, 20, 15, 0, tzinfo=datetime.timezone.utc
                        ).timestamp()
                        gap_local = type(orig_local)(
                            now_ts=dec20_ts,
                            current_session=orig_local.current_session,
                            today=orig_local.today,
                            period_start="2026-12-11",
                            period_end="2026-12-19",
                            period=orig_local.period,
                            week=orig_local.week,
                            month=orig_local.month,
                            today_locks=orig_local.today_locks,
                            recent_sessions=orig_local.recent_sessions,
                        )
                        gap_linked = LinkedAccountsState(
                            attendo_linked=True,
                            intra_linked=True,
                            login="msbayihi",
                            target_hours=30.0,
                            current_period=AttendancePeriod(
                                "Current period",
                                "2026-12-11",
                                "2026-12-19",
                                14.6,
                                [
                                    AttendanceDay("2026-12-11", 4.12, True),
                                    AttendanceDay("2026-12-12", 9.05, True),
                                    AttendanceDay("2026-12-13", 1.40, True),
                                    AttendanceDay("2026-12-19", 0.0, True),
                                ],
                            ),
                        )
                        pill.popup_win.update_content(gap_local, gap_linked)
                        self.assertEqual(
                            pill.popup_win.days_bar._day_labels,
                            ["Fri", "Sat", "Sun", "Sat", "Sun", "D6", "D7"],
                        )
                        self.assertEqual(pill.popup_win.days_bar._current_day, 5)
                        pill.popup_win.days_bar.set_hovered_index(3)
                        pill.popup_win._render_attendo_card()
                        self.assertIn(
                            "Sat, Dec 19", pill.popup_win.attendo_days_lbl.get_text()
                        )
                        self.assertIn(
                            "0h", pill.popup_win.attendo_days_lbl.get_text()
                        )
                        pill.popup_win.days_bar.set_hovered_index(5)
                        pill.popup_win._render_attendo_card()
                        self.assertIn(
                            "D6", pill.popup_win.attendo_days_lbl.get_text()
                        )
                        pill.popup_win.days_bar.set_hovered_index(None)
                    finally:
                        pill.popup_win.update_content(orig_local, orig_linked)

                    # Disabling show_locked_time hides the locked badge on Today card
                    cfg.show_locked_time = False
                    pill.popup_win.set_card_hovered("today", False)
                    pill.popup_win.update_content(
                        pill.local_snapshot, pill.linked_state
                    )
                    self.assertFalse(pill.popup_win.today_locked_badge.get_visible())
                    cfg.show_locked_time = True
                    pill.popup_win.update_content(
                        pill.local_snapshot, pill.linked_state
                    )
                    self.assertTrue(pill.popup_win.today_locked_badge.get_visible())

                    # Hit-testing over middle of windowed child widgets (HoverProgressBar / CountedDaysBar)
                    from gi.repository import Gtk as _GtkHit

                    for _ in range(10):
                        while _GtkHit.events_pending():
                            _GtkHit.main_iteration_do(False)
                    for expected_name, child_w in (
                        ("today", pill.popup_win.daily_progress),
                        ("period", pill.popup_win.period_progress),
                        ("attendo", pill.popup_win.days_bar),
                    ):
                        alloc = child_w.get_allocation()
                        coords = child_w.translate_coordinates(
                            pill.popup_win, alloc.width / 2.0, alloc.height / 2.0
                        )
                        self.assertIsNotNone(coords)
                        hit = pill.popup_win._update_hover_at_point(
                            coords[0], coords[1]
                        )
                        self.assertEqual(hit, expected_name)
                        self.assertTrue(pill.popup_win._card_hovered[expected_name])
                        for other in ("today", "period", "attendo"):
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
                        "_update_hover_from_pointer",
                        side_effect=lambda: (
                            pill.popup_win._update_hover_at_point(
                                dp_coords[0], dp_coords[1]
                            ),
                            False,
                        )[1],
                    ):
                        pill.popup_win._on_window_pointer_event(
                            pill.popup_win, SimpleNamespace(x=10.0, y=10.0)
                        )
                        self.assertTrue(pill.popup_win._card_hovered["today"])
                        pill.popup_win._on_window_leave(
                            pill.popup_win,
                            SimpleNamespace(
                                window=object(), detail=_GdkHit.NotifyType.NONLINEAR
                            ),
                        )
                        self.assertTrue(pill.popup_win._card_hovered["today"])
                    pill.popup_win._on_window_leave(
                        pill.popup_win,
                        SimpleNamespace(
                            window=pill.popup_win.get_window(),
                            detail=_GdkHit.NotifyType.NONLINEAR,
                        ),
                    )
                    self.assertFalse(any(pill.popup_win._card_hovered.values()))
                elif mode == "done":
                    self.assertEqual(
                        pill.popup_win.today_right_lbl.get_text(), "Done ✓"
                    )
                    self.assertFalse(pill.popup_win.period_hover_badge.get_visible())
                    pill.linked_state.target_hours = 24.0
                    pill.popup_win.update_content(
                        pill.local_snapshot, pill.linked_state
                    )
                    self.assertEqual(
                        pill.popup_win.period_right_lbl.get_text(), "Goal reached"
                    )
                pill.popup_win.hide()
                self.assertFalse(any(pill.popup_win._card_hovered.values()))
                self.assertFalse(pill.popup_win.daily_progress._hovered)
                self.assertFalse(pill.popup_win.period_progress._hovered)
                self.assertFalse(pill.popup_win.days_bar._show_labels)
                if mode == "active":
                    pill.history_win.open_window(pill.local_snapshot, pill.linked_state)
                    self.assertTrue(pill.history_win.get_visible())
                    pill.history_win.hide()

                    from gi.repository import Gtk as _Gtk

                    self.assertIs(pill.settings_win, pill.popup_win.settings_panel)
                    self.assertIsInstance(pill.popup_win.settings_panel, _Gtk.Box)
                    self.assertFalse(pill.settings_win.contains_screen_point(100, 100))

                    # Switching to Settings via top header SVG gear keeps popup open, hides main header, and blocks outside dismiss
                    self.assertFalse(hasattr(pill.popup_win, "nav_overview_btn"))
                    self.assertFalse(hasattr(pill.popup_win, "nav_settings_btn"))
                    pill.popup_win.toggle_near(
                        pill, pill.local_snapshot, pill.linked_state
                    )
                    self.assertTrue(pill.popup_win.allows_outside_dismiss)
                    pill.popup_win.settings_icon_btn.clicked()
                    self.assertTrue(pill.popup_win.get_visible())
                    self.assertTrue(pill.settings_win.get_visible())
                    self.assertEqual(
                        pill.popup_win.stack.get_visible_child_name(), "settings"
                    )
                    self.assertFalse(pill.popup_win.main_header_wrap.get_visible())
                    self.assertTrue(
                        pill.popup_win.settings_icon_btn.get_style_context().has_class(
                            "pinned"
                        )
                    )
                    self.assertFalse(pill.popup_win.allows_outside_dismiss)
                    pill.popup_win._opened_at = 0.0
                    pill.popup_win._on_focus_out(pill.popup_win, None)
                    self.assertTrue(pill.popup_win.get_visible())

                    # Cancel returns to Overview inside the same popup card
                    pill.settings_win.cancel_btn.clicked()
                    self.assertTrue(pill.popup_win.get_visible())
                    self.assertEqual(
                        pill.popup_win.stack.get_visible_child_name(), "overview"
                    )
                    self.assertTrue(pill.popup_win.main_header_wrap.get_visible())
                    self.assertTrue(pill.popup_win.allows_outside_dismiss)
                    self.assertFalse(
                        pill.popup_win.settings_icon_btn.get_style_context().has_class(
                            "pinned"
                        )
                    )
                    pill.popup_win._on_focus_out(pill.popup_win, None)
                    self.assertFalse(pill.popup_win.get_visible())

                    # Re-open directly on Settings (simulating right-click)
                    pill.settings_win.open_window(pill.linked_state)
                    self.assertTrue(pill.popup_win.get_visible())
                    self.assertTrue(pill.settings_win.get_visible())
                    self.assertEqual(
                        set(pill.settings_win._period_day_buttons.keys()),
                        {None, 0, 1, 2, 3, 4, 5, 6},
                    )
                    self.assertIn("none", pill.settings_win._browser_buttons)
                    self.assertIsNotNone(pill.settings_win.clear_cookies_btn)
                    self.assertIsNotNone(pill.settings_win.relink_btn)
                    self.assertIsNotNone(pill.settings_win.refresh_combo)
                    for removed in (
                        "intra_login_entry",
                        "attendo_token_entry",
                        "period_target_spin",
                        "open_intra_btn",
                        "open_attendo_btn",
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
                    self.assertEqual(
                        set(pill.settings_win._tab_buttons.keys()),
                        {"general", "goals", "alerts", "about"},
                    )
                    for tab_name in ("general", "goals", "alerts", "about"):
                        pill.settings_win._switch_tab(tab_name)
                        self.assertEqual(
                            pill.settings_win.settings_stack.get_visible_child_name(),
                            tab_name,
                        )
                    pill.settings_win._switch_tab("general")

                    self.assertTrue(hasattr(pill.settings_win, "show_locked_time_switch"))
                    self.assertTrue(hasattr(pill.settings_win, "idle_flash_switch"))
                    self.assertEqual(
                        pill.settings_win.idle_flash_switch.get_active(),
                        pill.config_service.config.idle_flash_enabled,
                    )
                    for attr in (
                        "idle_min_spin",
                        "idle_sec_spin",
                        "idle_overlay_switch",
                        "idle_opacity_scale",
                        "idle_overlay_size_scale",
                        "overlay_size_preview",
                        "_overlay_size_preset_buttons",
                        "idle_preview_btn",
                        "_overlay_color_buttons",
                        "period_target_stepper",
                        "default_target_stepper",
                        "day_target_stepper",
                        "_goal_slot_tiles",
                        "_goal_mode_buttons",
                        "_weekly_off_buttons",
                        "day_off_switch",
                        "silence_idle_off_days_switch",
                        "goals_summary_box",
                        "sound_switch",
                        "sound_preset_combo",
                        "sound_volume_scale",
                        "sound_test_btn",
                    ):
                        self.assertTrue(hasattr(pill.settings_win, attr))
                    self.assertEqual(len(pill.settings_win._goal_slot_tiles), 7)
                    self.assertEqual(
                        set(pill.settings_win._overlay_size_preset_buttons.keys()),
                        {"small", "medium", "large", "full"},
                    )
                    from gi.repository import Gtk as _Gtk

                    self.assertEqual(
                        pill.popup_win.pin_icon.get_halign(), _Gtk.Align.CENTER
                    )
                    self.assertEqual(
                        pill.popup_win.pin_icon.get_valign(), _Gtk.Align.CENTER
                    )
                    self.assertEqual(
                        pill.popup_win.refresh_icon.get_halign(), _Gtk.Align.CENTER
                    )
                    self.assertEqual(
                        pill.popup_win.refresh_icon.get_valign(), _Gtk.Align.CENTER
                    )
                    self.assertIsNotNone(pill.popup_win.pin_icon._svg_pixbuf)
                    self.assertGreaterEqual(
                        pill.popup_win.pin_icon._svg_pixbuf.get_width(), 48
                    )
                    self.assertIsNotNone(pill.popup_win.refresh_icon._svg_pixbuf)
                    self.assertGreaterEqual(
                        pill.popup_win.refresh_icon._svg_pixbuf.get_width(), 48
                    )
                    self.assertIsNotNone(pill.popup_win.pin_icon._rsvg_handle)
                    self.assertIsNotNone(pill.popup_win.refresh_icon._rsvg_handle)
                    self.assertIsNotNone(pill.popup_win.settings_icon._rsvg_handle)
                    self.assertEqual(
                        pill.settings_win.idle_overlay_switch.get_active(),
                        pill.config_service.config.idle_overlay_enabled,
                    )
                    self.assertEqual(
                        int(round(pill.settings_win.idle_opacity_scale.get_value())),
                        int(
                            round(pill.config_service.config.idle_overlay_opacity * 100)
                        ),
                    )
                    self.assertEqual(
                        int(
                            round(pill.settings_win.idle_overlay_size_scale.get_value())
                        ),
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
                    self.assertTrue(
                        pill.settings_win.acc_sync_revealer.get_reveal_child()
                    )
                    pill.settings_win.acc_adv_btn.clicked()
                    self.assertTrue(
                        pill.settings_win.acc_adv_revealer.get_reveal_child()
                    )
                    pill.settings_win.about_maint_btn.clicked()
                    self.assertTrue(
                        pill.settings_win.about_maint_revealer.get_reveal_child()
                    )
                    self.assertFalse(pill.settings_win.is_modal_open)
                    pill.settings_win._is_child_modal_open = lambda: True
                    self.assertTrue(pill.settings_win.is_modal_open)
                    pill.settings_win._is_child_modal_open = (
                        pill.web_login_win.get_visible
                    )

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

            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()
