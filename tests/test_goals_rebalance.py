"""Unit tests for auto-rebalance and off-day limits in goals planning."""

import datetime
import os
import unittest
from unittest.mock import patch

from xattendo_widget.core.calculator import (
    build_simulated_local_and_linked,
    calculate_daily_average_target,
    can_add_off_day,
    compute_auto_daily_plan,
    compute_period_goals_plan,
    max_weekly_off_days,
    min_working_days_for_hours,
)
from xattendo_widget.models import (
    AttendanceDay,
    AttendancePeriod,
    LinkedAccountsState,
    UserConfig,
)


class TestGoalsRebalance(unittest.TestCase):
    def test_auto_rebalance_and_off_day_limits(self):
        # 1. Physical 24h/day minimum working days and max weekly off days
        self.assertEqual(min_working_days_for_hours(0.0), 0)
        self.assertEqual(min_working_days_for_hours(24.0), 1)
        self.assertEqual(min_working_days_for_hours(30.0), 2)
        self.assertEqual(min_working_days_for_hours(50.0), 3)
        self.assertEqual(
            max_weekly_off_days(24.0), 5
        )  # 30h hard floor -> min 2 working days -> max 5 off days
        self.assertEqual(max_weekly_off_days(30.0), 5)
        self.assertEqual(max_weekly_off_days(50.0), 4)

        # 2. UserConfig clamps 7 weekly off days down to 5 for 30h target
        clamped_cfg = UserConfig.from_dict(
            {"periodTargetHours": 30.0, "offWeekdays": [0, 1, 2, 3, 4, 5, 6]}
        )
        self.assertEqual(clamped_cfg.off_weekdays, [0, 1, 2, 3, 4])
        self.assertEqual(clamped_cfg.to_dict()["offWeekdays"], [0, 1, 2, 3, 4])

        # 3. Auto-rebalance around pinned custom days (30h across Mon-Fri, Sat/Sun off)
        local, linked = build_simulated_local_and_linked("active")
        linked.target_hours = 30.0
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-11-23",
            end="2026-11-29",
            total=0.0,
            days=[],
        )
        # Mon(0)=8h (480m), Tue(1)=8h (480m) pinned -> 30 - 16 = 14h across Wed/Thu/Fri (4h 40m/day)
        plan = compute_auto_daily_plan(
            local,
            linked,
            today_iso="2026-11-23",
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
            today_iso="2026-11-23",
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
            today_iso="2026-11-23",
            off_weekdays=[5, 6],
            manual_daily_targets={1: 480, 2: 480},
        )
        self.assertFalse(d_unpinned_mon.is_manual_target)
        self.assertAlmostEqual(
            d_unpinned_mon.daily_target_seconds, (14.0 / 3.0) * 3600.0, places=1
        )

        # 4. Mid-period: past Mon override is ignored; remaining Wed=8h reduces Thu & Fri
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-11-23",
            end="2026-11-29",
            total=12.0,
            days=[
                AttendanceDay("2026-11-23", 6.0, True),
                AttendanceDay("2026-11-24", 6.0, True),
            ],
        )
        plan_mid = compute_auto_daily_plan(
            local,
            linked,
            today_iso="2026-11-25",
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
            today_iso="2026-11-25",
            off_weekdays=[5, 6],
            manual_daily_targets={3: 600, 4: 600},
        )
        self.assertEqual(d_over.daily_target_seconds, 0.0)
        self.assertTrue(d_over.done)
        self.assertEqual(d_over.fraction, 1.0)

        # 6. exceeds_24h flag when pinned low hours push remaining day > 24h (26h left, Wed=1h, Thu=1h -> Fri=24h? No, 28h left -> Fri=26h)
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-11-23",
            end="2026-11-29",
            total=2.0,
            days=[
                AttendanceDay("2026-11-23", 1.0, True),
                AttendanceDay("2026-11-24", 1.0, True),
            ],
        )
        plan_over24 = compute_auto_daily_plan(
            local,
            linked,
            today_iso="2026-11-25",
            off_weekdays=[5, 6],
            manual_daily_targets={2: 60, 3: 60},
        )
        self.assertTrue(plan_over24.exceeds_24h)

        # 7. can_add_off_day blocks 6th weekly off day and impossible one-off skipped dates
        ok_5, reason_5, _, _ = can_add_off_day(
            local,
            linked,
            today_iso="2026-11-25",
            off_weekdays=[0, 1, 5, 6],
            add_weekday=4,
        )
        self.assertTrue(ok_5)
        self.assertEqual(reason_5, "")

        ok_6, reason_6, min_d6, _ = can_add_off_day(
            local,
            linked,
            today_iso="2026-11-25",
            off_weekdays=[0, 1, 2, 5, 6],
            add_weekday=3,
        )
        self.assertFalse(ok_6)
        self.assertEqual(reason_6, "weekly_limit")
        self.assertEqual(min_d6, 2)

        # 18h remaining across Wed..Fri; skipping Sat/Sun leaves 3 days. Adding 2 more skipped days leaves 1 day (< 1 day? 18h <= 24h so 1 day OK),
        # but if 26h remain (e.g. 2 days min), skipping down to 1 day is blocked with period_limit
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-11-23",
            end="2026-11-29",
            total=4.0,
            days=[
                AttendanceDay("2026-11-23", 2.0, True),
                AttendanceDay("2026-11-24", 2.0, True),
            ],
        )
        ok_p, reason_p, min_dp, _ = can_add_off_day(
            local,
            linked,
            today_iso="2026-11-25",
            off_weekdays=[5, 6],
            skipped_dates=["2026-11-26"],
            add_skipped_date="2026-11-27",
        )
        self.assertFalse(ok_p)
        self.assertEqual(reason_p, "period_limit")
        self.assertEqual(min_dp, 2)

        # 7b. Set today's target -> switch to Auto -> next-day shortfall/surplus recalculates
        linked.target_hours = 30.0
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-12-10",
            end="2026-12-16",
            total=0.0,
            days=[],
        )
        plan_thu = compute_auto_daily_plan(
            local,
            linked,
            today_iso="2026-12-10",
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
            today_iso="2026-12-10",
            off_weekdays=[4],
            manual_daily_targets={3: 345},
        )
        self.assertTrue(d_thu.is_manual_target)
        self.assertAlmostEqual(d_thu.daily_target_seconds, 345 * 60.0, places=1)

        # Day 3 (Sat 2026-12-12, after Fri off): 1 counted day (Thu 10) -> 6 remaining slots (Sat 12..Thu 17)
        # Thu missed target (only 2.0h logged) -> 28h / 6 = 4.667h; date-scoped override on Dec 10 does not leak to Dec 17
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-12-10",
            end="2026-12-16",
            total=2.0,
            days=[AttendanceDay("2026-12-10", 2.0, True)],
        )
        plan_sat_miss = compute_auto_daily_plan(
            local,
            linked,
            today_iso="2026-12-12",
            off_weekdays=[4],
            date_daily_targets={"2026-12-10": 345},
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
            today_iso="2026-12-12",
            off_weekdays=[4],
            date_daily_targets={"2026-12-10": 345},
        )
        self.assertFalse(d_sat_miss.is_manual_target)
        self.assertAlmostEqual(
            d_sat_miss.daily_target_seconds, (28.0 / 6.0) * 3600.0, places=1
        )

        # Day 3 (Sat 2026-12-12): Thu exceeded target (8.0h logged) -> 22h / 6 = 3.667h
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-12-10",
            end="2026-12-16",
            total=8.0,
            days=[AttendanceDay("2026-12-10", 8.0, True)],
        )
        plan_sat_over = compute_auto_daily_plan(
            local,
            linked,
            today_iso="2026-12-12",
            off_weekdays=[4],
            date_daily_targets={"2026-12-10": 345},
        )
        self.assertAlmostEqual(plan_sat_over.remaining_period_hours, 22.0, places=2)
        self.assertAlmostEqual(plan_sat_over.auto_per_day_hours, 22.0 / 6.0, places=3)

        # 8. GTK UI tests for Auto-rebalance and Off-days limit
        if os.environ.get("DISPLAY"):
            from run import AppController

            ctrl = AppController(simulate="active")
            try:
                pill = ctrl.pill
                sw = pill.settings_win
                # Set deterministic period: 30h across Mon-Fri (Sat/Sun off)
                linked_ui = LinkedAccountsState(
                    attendo_linked=True,
                    target_hours=30.0,
                    current_period=AttendancePeriod(
                        label="Current period",
                        start="2026-11-23",
                        end="2026-11-29",
                        total=0.0,
                        days=[],
                    ),
                )
                with patch(
                    "xattendo_widget.core.formatting.campus_today",
                    return_value=datetime.date(2026, 11, 23),
                ):
                    sw.open_window(linked_ui, local)
                    sw._draft_off_weekdays = {5, 6}
                    sw._draft_skipped_dates = []
                    sw._draft_unskipped_dates = []
                    sw._draft_date_targets = {"2026-11-23": 480, "2026-11-24": 480}
                    sw._draft_day_targets = {}
                    sw._draft_manual_enabled = True
                    sw._refresh_goals_ui()

                    # Clicking Reset to auto keeps Mon/Tue=8h and recalculates Wed/Thu/Fri to 4h 40m
                    sw.reset_all_auto_btn.clicked()
                    self.assertFalse(sw._draft_manual_enabled)
                    self.assertEqual(
                        sw._draft_date_targets, {"2026-11-23": 480, "2026-11-24": 480}
                    )
                    self.assertEqual(sw._goal_slot_tiles[0][2].get_text(), "8h 00")
                    self.assertEqual(sw._goal_slot_tiles[2][2].get_text(), "4h 40")

                    # Clicking day tile opens day editor; clicking same tile again closes it
                    self.assertIsNone(sw._selected_goal_date)
                    self.assertFalse(sw.day_editor_revealer.get_reveal_child())
                    sw._select_goal_slot(2)
                    self.assertEqual(sw._selected_goal_date, "2026-11-25")
                    self.assertTrue(sw.day_editor_revealer.get_reveal_child())
                    sw.day_target_stepper.plus_btn.clicked()
                    self.assertFalse(sw._draft_manual_enabled)
                    self.assertIn("2026-11-25", sw._draft_date_targets)
                    sw._select_goal_slot(2)
                    self.assertIsNone(sw._selected_goal_date)
                    self.assertFalse(sw.day_editor_revealer.get_reveal_child())

                    # When ALL remaining working days are overridden, clicking Reset to auto clears overrides
                    sw._draft_date_targets = {
                        "2026-11-23": 360,
                        "2026-11-24": 360,
                        "2026-11-25": 360,
                        "2026-11-26": 360,
                        "2026-11-27": 360,
                    }
                    sw._draft_manual_enabled = True
                    sw._refresh_goals_ui()
                    sw.reset_all_auto_btn.clicked()
                    self.assertEqual(sw._draft_date_targets, {})
                    self.assertEqual(sw._goal_slot_tiles[0][2].get_text(), "6h 00")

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
