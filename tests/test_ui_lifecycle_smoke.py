"""GTK smoke tests for onboarding, update simulations, idle flash, and timer scheduling."""

import os
import unittest
from unittest.mock import patch

from xattendo_widget.models import normalize_hex_color
from xattendo_widget.services.update_service import UpdateInfo


class TestUiLifecycleSmoke(unittest.TestCase):
    def test_gtk_onboarding_update_and_idle_smoke(self):
        if not os.environ.get("DISPLAY"):
            self.skipTest("No DISPLAY available")
        from run import AppController
        from xattendo_widget.ui.styles import install_css

        install_css()
        ctrl = AppController(simulate="active")
        try:
            pill = ctrl.pill
            self.assertIsNotNone(pill)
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
        ctrl_upd = AppController(simulate="update")
        try:
            pill = ctrl_upd.pill
            self.assertIsNotNone(pill)
            sim_info = UpdateInfo(
                version="9.9.9",
                download_url="simulate://update",
                notes="Test notes",
                mandatory=True,
            )
            pill._apply_pending_update(sim_info)
            pill.popup_win.toggle_near(pill, pill.local_snapshot, pill.linked_state)
            self.assertTrue(pill.popup_win.get_visible())
            self.assertTrue(pill.popup_win.is_force_update_active)
            self.assertEqual(pill.popup_win.stack.get_visible_child_name(), "update")
            self.assertFalse(pill.popup_win.nav_overview_btn.get_sensitive())
            self.assertFalse(pill.popup_win.nav_settings_btn.get_sensitive())
            pill.popup_win._switch_page("overview")
            self.assertEqual(pill.popup_win.stack.get_visible_child_name(), "update")
            self.assertTrue(pill.pill.get_style_context().has_class("update-required"))

            # Optional update keeps tabs enabled and shows Overview banner
            opt_info = UpdateInfo(
                version="9.9.9", download_url="simulate://update", mandatory=False
            )
            pill._apply_pending_update(opt_info)
            self.assertFalse(pill.popup_win.is_force_update_active)
            self.assertTrue(pill.popup_win.nav_overview_btn.get_sensitive())
            self.assertTrue(pill.popup_win.update_banner_box.get_visible())
        finally:
            if ctrl_upd.pill is not None:
                ctrl_upd.pill.cleanup()

        # Pre-lock idle flash simulation smoke test (without mutating user's config.json)
        ctrl_idle = AppController(simulate="idle")
        try:
            pill = ctrl_idle.pill
            self.assertIsNotNone(pill)
            self.assertTrue(pill._idle_flashing)
            self.assertTrue(pill.pill.get_style_context().has_class("idle-warning"))
            self.assertTrue(pill.pill.get_style_context().has_class("idle-flash-on"))
            self.assertEqual(pill.ring_widget._state, "alert_bright")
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
            self.assertFalse(pill.pill.get_style_context().has_class("idle-flash-on"))
            self.assertEqual(pill.ring_widget._state, "alert")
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
                self.assertFalse(
                    pill.pill.get_style_context().has_class("idle-warning")
                )
                self.assertEqual(pill.ring_widget._state, "active")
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

    def test_schedule_account_sync_preserves_update_and_onboarding_timers(self):
        if not os.environ.get("DISPLAY"):
            self.skipTest("No DISPLAY available")
        try:
            from run import AppController
        except ImportError:
            self.skipTest("PyGObject (gi) not installed")
        with patch("xattendo_widget.ui.pill.window.is_x11_session", return_value=False):
            ctrl = AppController(simulate="active")
            try:
                pill = ctrl.pill
                pill._update_check_source_id = 99991
                pill._onboarding_timer_id = 99992
                with patch("gi.repository.GLib.source_remove") as mock_remove:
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
