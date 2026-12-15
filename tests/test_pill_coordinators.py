"""Headless unit tests for extracted PillWindow coordinators and runtime view model."""

from types import SimpleNamespace
import unittest

from xattendo_widget.core.simulation import build_simulated_local_and_linked
from xattendo_widget.models import DailyTargetProgress, UserConfig
from xattendo_widget.services.update_service import UpdateInfo
from xattendo_widget.ui.pill.idle_coordinator import IdleFlashCoordinator
from xattendo_widget.ui.pill.runtime import (
    compute_pill_tick_state,
    resolve_local_for_ui,
)
from xattendo_widget.ui.pill.scheduler import NotificationEvaluator


class TestPillCoordinators(unittest.TestCase):
    def test_notification_evaluator_deduplicates_milestones(self):
        sent = []
        evaluator = NotificationEvaluator()
        cfg = UserConfig(
            notifications_enabled=True,
            goal_reached_notify=True,
            almost_goal_enabled=True,
            almost_goal_minutes=15,
        )

        almost_daily = DailyTargetProgress(
            remaining_period_hours=10.0,
            remaining_days=3,
            daily_target_seconds=4 * 3600.0,
            today_net_seconds=3 * 3600.0 + 50 * 60.0,
            remaining_today_seconds=10 * 60.0,
            fraction=0.95,
            done=False,
        )
        evaluator.evaluate(
            cfg,
            almost_daily,
            almost_daily.today_net_seconds,
            20 * 3600.0,
            40.0,
            "2026-11-23",
            "",
            lambda t, b, e: sent.append((t, b, e)),
            today_iso="2026-11-25",
        )
        evaluator.evaluate(
            cfg,
            almost_daily,
            almost_daily.today_net_seconds,
            20 * 3600.0,
            40.0,
            "2026-11-23",
            "",
            lambda t, b, e: sent.append((t, b, e)),
            today_iso="2026-11-25",
        )
        self.assertEqual(len(sent), 1)
        self.assertIn("2026-11-25-daily-almost", evaluator.triggered_events)

        done_daily = DailyTargetProgress(
            remaining_period_hours=0.0,
            remaining_days=1,
            daily_target_seconds=4 * 3600.0,
            today_net_seconds=4 * 3600.0,
            remaining_today_seconds=0.0,
            fraction=1.0,
            done=True,
        )
        evaluator.evaluate(
            cfg,
            done_daily,
            done_daily.today_net_seconds,
            40 * 3600.0,
            40.0,
            "2026-11-23",
            "15:30",
            lambda t, b, e: sent.append((t, b, e)),
            today_iso="2026-11-25",
        )
        self.assertEqual(len(sent), 3)  # daily-done + period goal-reached

    def test_idle_flash_coordinator_should_flash_rules(self):
        cfg = UserConfig(
            idle_flash_enabled=True, idle_flash_seconds=120, idle_overlay_enabled=True
        )
        fake_pill = SimpleNamespace(
            config_service=SimpleNamespace(config=cfg),
            simulate=None,
            _idle_monitor=SimpleNamespace(get_idle_seconds=lambda: 150.0),
            _x11_monitor=SimpleNamespace(screensaver_active=False),
            _hidden_by_env=False,
        )
        coord = IdleFlashCoordinator(fake_pill)
        self.assertTrue(coord.should_flash(locked_now=False))
        self.assertFalse(coord.should_flash(locked_now=True))

        fake_pill._x11_monitor.screensaver_active = True
        self.assertFalse(coord.should_flash(locked_now=False))
        fake_pill._x11_monitor.screensaver_active = False

        fake_pill._idle_monitor = SimpleNamespace(get_idle_seconds=lambda: 60.0)
        self.assertFalse(coord.should_flash(locked_now=False))

    def test_compute_pill_tick_state_and_resolve_local(self):
        local, linked = build_simulated_local_and_linked("active")
        cfg = UserConfig(pill_display_mode="hms", show_pill_eta=True)
        vm = compute_pill_tick_state(
            local, linked, cfg, None, None, False, now_clock_str="16:00"
        )
        self.assertEqual(vm.ring_state, "active")
        self.assertFalse(vm.update_required)
        self.assertIsNotNone(vm.eta_text)

        upd = UpdateInfo(
            version="2.0.0", download_url="https://example.com/app.pyz", mandatory=True
        )
        vm_upd = compute_pill_tick_state(local, linked, cfg, upd, None, False)
        self.assertTrue(vm_upd.update_required)
        self.assertIn("2.0.0", vm_upd.eta_text or "")

        # Interpolation bumps live session net_seconds when not simulated
        bumped = resolve_local_for_ui(
            local, last_poll_mono=100.0, simulate=None, now_mono=102.0
        )
        self.assertAlmostEqual(
            bumped.today.net_seconds, local.today.net_seconds + 2.0, places=2
        )
