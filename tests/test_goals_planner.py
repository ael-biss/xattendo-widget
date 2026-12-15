"""Unit tests for manual daily targets, 30h floor, bonus days, and validation."""

import datetime
import os
import unittest
from unittest.mock import patch

from xattendo_widget.core.calculator import (
    build_simulated_local_and_linked,
    calculate_daily_average_target,
    can_add_off_day,
    compute_period_goals_plan,
    compute_period_skipped_indices,
    max_weekly_off_days,
    min_working_days_for_hours,
    resolve_effective_period_target,
)
from xattendo_widget.models import (
    AttendanceDay,
    AttendancePeriod,
    LinkedAccountsState,
    UserConfig,
)


class TestGoalsPlanner(unittest.TestCase):
    def test_manual_daily_target_and_skip_off_days(self):
        local, linked = build_simulated_local_and_linked("active")
        # Set explicit Mon..Sun period starting 2026-11-23 (Mon) to 2026-11-29 (Sun)
        p_start = "2026-11-23"
        p_end = "2026-11-29"
        linked.current_period = AttendancePeriod(
            label="Current period",
            start=p_start,
            end=p_end,
            total=12.0,
            days=[
                AttendanceDay("2026-11-23", 6.0, True),
                AttendanceDay("2026-11-24", 6.0, True),
            ],
        )
        # Today = Wed 2026-11-25. Remaining = 30 - 12 = 18h across Wed..Sun (5 days).
        # Skipping Sat (5) and Sun (6) -> 3 active days left (Wed, Thu, Fri) -> 18h / 3 = 6h/day
        d_skip_wknd = calculate_daily_average_target(
            local,
            linked,
            3.0 * 3600.0,
            today_iso="2026-11-25",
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
            today_iso="2026-11-25",
            off_weekdays=[5, 6],
            skipped_dates=["2026-11-26"],
        )
        self.assertEqual(d_skip_extra.remaining_days, 2)
        self.assertAlmostEqual(
            d_skip_extra.daily_target_seconds, 9.0 * 3600.0, places=1
        )

        # Today is Saturday (off weekday) -> is_off_day=True, daily_target_seconds=0, done=True
        d_today_off = calculate_daily_average_target(
            local,
            linked,
            1.0 * 3600.0,
            today_iso="2026-11-28",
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
            today_iso="2026-11-25",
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
            today_iso="2026-11-25",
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
            today_iso="2026-11-25",
            off_weekdays=[5, 6],
            skip_off_days_in_period=False,
        )
        self.assertEqual(d_no_skip_period.remaining_days, 5)
        self.assertAlmostEqual(
            d_no_skip_period.daily_target_seconds, 3.6 * 3600.0, places=1
        )

        # Period skipped indices helper (Mon=0..Sun=6 -> Sat=5, Sun=6, Thu=3)
        self.assertEqual(
            compute_period_skipped_indices(
                p_start, off_weekdays=[5, 6], skipped_dates=["2026-11-26"]
            ),
            {3, 5, 6},
        )

        # Open Attendo period where cp.end is only the last logged day so far (2026-12-03..2026-12-04, today=2026-12-05)
        linked_open = LinkedAccountsState(
            attendo_linked=True,
            target_hours=30.0,
            current_period=AttendancePeriod(
                label="Current period",
                start="2026-12-03",
                end="2026-12-04",
                total=6.167,
                days=[
                    AttendanceDay("2026-12-03", 3.0, True),
                    AttendanceDay("2026-12-04", 3.167, True),
                ],
            ),
        )
        d_open_no_off = calculate_daily_average_target(
            local,
            linked_open,
            0.0,
            today_iso="2026-12-05",
        )
        self.assertEqual(d_open_no_off.remaining_days, 5)
        self.assertAlmostEqual(d_open_no_off.remaining_period_hours, 23.833, places=2)
        self.assertAlmostEqual(
            d_open_no_off.daily_target_seconds, (23.833 / 5.0) * 3600.0, places=0
        )

        # Sat (2026-12-05) & Sun (2026-12-06) off -> Sat is off day, 3 working days (Mon, Tue, Wed)
        d_open_sat_off = calculate_daily_average_target(
            local,
            linked_open,
            0.0,
            today_iso="2026-12-05",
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
            today_iso="2026-12-07",
            off_weekdays=[2],
            skip_off_days_in_period=True,
        )
        self.assertFalse(d_open_mon.is_off_day)
        self.assertEqual(d_open_mon.remaining_days, 4)

    def test_goals_tab_30h_floor_bonus_days_surplus_and_validation(self):
        # 1. 30h hard floor & personal target > 30h honored everywhere
        self.assertEqual(resolve_effective_period_target(10.0, None), (30.0, 30.0))
        self.assertEqual(resolve_effective_period_target(40.0, None), (40.0, 30.0))
        clamped_cfg = UserConfig.from_dict(
            {
                "periodTargetHours": 10.0,
                "dateDailyTargets": {"2026-12-10": 600, "bad": 120},
                "unskippedDates": ["2026-12-13T10:00:00Z", "invalid"],
            }
        )
        self.assertEqual(clamped_cfg.period_target_hours, 30.0)
        self.assertEqual(clamped_cfg.date_daily_targets, {"2026-12-10": 600})
        self.assertEqual(clamped_cfg.unskipped_dates, ["2026-12-13"])

        local, linked = build_simulated_local_and_linked("active")
        linked.target_hours = 30.0
        # 2. Past counted days locked, uncounted ("didn't eat") bonus day adds hours without consuming 7 counted days
        # Mon Nov 23 (6h, counted), Tue Nov 24 (4h, NOT counted bonus), Wed Nov 25 (6h, counted)
        # Today = Thu Nov 26. Counted so far = 2/7 -> 5 slots left (Thu Nov 26 .. Mon Nov 30; note Mon Nov 30 repeats Mon!)
        linked.current_period = AttendancePeriod(
            label="Current period",
            start="2026-11-23",
            end="2026-11-29",
            total=16.0,
            days=[
                AttendanceDay("2026-11-23", 6.0, True),
                AttendanceDay("2026-11-24", 4.0, False),
                AttendanceDay("2026-11-25", 6.0, True),
            ],
        )
        # Personal target = 35h; achieved prior = 16h (12h counted + 4h bonus); remaining = 19h across 5 slots (Thu..Mon)
        # Pin Thu Nov 26 = 10h (600m) -> remaining 9h across 4 future slots = 2.25h/day
        plan = compute_period_goals_plan(
            local,
            linked,
            today_net_sec=0.0,
            fallback_target_hours=35.0,
            today_iso="2026-11-26",
            date_daily_targets={"2026-11-26": 600},
        )
        self.assertEqual(plan.attendo_min_hours, 30.0)
        self.assertEqual(plan.target_hours, 35.0)
        self.assertAlmostEqual(plan.achieved_prior_hours, 16.0, places=2)
        self.assertEqual(len(plan.bonus_days), 1)
        self.assertEqual(plan.bonus_days[0].date, "2026-11-24")
        self.assertAlmostEqual(plan.bonus_days[0].hours, 4.0, places=2)
        self.assertEqual(plan.counted_days_so_far, 2)
        self.assertEqual(len(plan.slots), 7)
        self.assertEqual(plan.slots[0].status, "past_done")
        self.assertFalse(plan.slots[0].is_editable)
        self.assertFalse(plan.slots[0].can_toggle_off)
        self.assertEqual(plan.slots[1].status, "past_done")
        self.assertEqual(plan.slots[2].date, "2026-11-26")
        self.assertEqual(plan.slots[2].status, "today")
        self.assertAlmostEqual(plan.today_target_hours, 10.0, places=2)
        # Mon Nov 30 (slot 6) is NOT confused with past Mon Nov 23 and gets auto 2.25h
        self.assertEqual(plan.slots[6].date, "2026-11-30")
        self.assertAlmostEqual(plan.slots[6].target_hours, 2.25, places=2)
        self.assertTrue(plan.is_valid)

        # 3. Live today surplus reduces future days while keeping today's target stable
        plan_surplus = compute_period_goals_plan(
            local,
            linked,
            today_net_sec=12.0 * 3600.0,  # 2h surplus over 10h today target
            fallback_target_hours=35.0,
            today_iso="2026-11-26",
            date_daily_targets={"2026-11-26": 600},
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
            today_iso="2026-11-26",
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=120,  # 5 * 2h = 10h + 16h prior = 26h < 30h
        )
        self.assertFalse(plan_short.is_valid)
        self.assertEqual(plan_short.invalid_reason, "shortfall")
        self.assertAlmostEqual(plan_short.shortfall_hours, 4.0, places=2)

        ok_short, reason_short, _, _ = can_add_off_day(
            local,
            linked,
            today_iso="2026-11-26",
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=180,  # 5 * 3h = 15h + 16h = 31h (ok), removing 1 day -> 28h < 30h
            add_skipped_date="2026-11-27",
        )
        self.assertFalse(ok_short)
        self.assertEqual(reason_short, "shortfall_limit")

        # 5. unskipped_dates overrides recurring off_weekdays for a single date
        plan_unskip = compute_period_goals_plan(
            local,
            linked,
            today_net_sec=0.0,
            fallback_target_hours=30.0,
            today_iso="2026-11-26",
            off_weekdays=[5, 6],  # Sat, Sun off
            unskipped_dates=["2026-11-28"],  # Work this Saturday only
        )
        sat_slot = next(s for s in plan_unskip.slots if s.date == "2026-11-28")
        self.assertFalse(sat_slot.is_off)

        # 6. GTK UI: past tile is read-only, shortfall disables Save button
        if os.environ.get("DISPLAY"):
            from run import AppController

            ctrl = AppController(simulate="active")
            try:
                pill = ctrl.pill
                sw = pill.settings_win
                with patch(
                    "xattendo_widget.core.formatting.campus_today",
                    return_value=datetime.date(2026, 11, 26),
                ):
                    sw.open_window(linked, local)
                    sw._draft_off_weekdays = set()
                    sw._draft_skipped_dates = []
                    sw._draft_unskipped_dates = []
                    sw._draft_date_targets = {}
                    sw._refresh_goals_ui()
                    self.assertTrue(sw.goals_bonus_box.get_visible())
                    self.assertTrue(sw.goals_bonus_title_lbl.get_visible())
                    self.assertTrue(sw.save_btn.get_sensitive())
                    self.assertIn("Attendo min", sw.attendo_min_badge.get_text())
                    self.assertEqual(
                        sw.goals_status_pill.get_text(), "Plan meets target ✓"
                    )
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
                    self.assertTrue(
                        sw._goal_slot_tiles[3][0]
                        .get_style_context()
                        .has_class("pinned")
                    )
                    self.assertTrue(sw.day_rebalance_banner.get_visible())
                    self.assertIn("rebalance", sw.day_rebalance_banner.get_text())

                    # Switching to Fixed 2h/day triggers shortfall, shows error box, and disables Save
                    sw._draft_default_target_min = 120
                    sw._goal_mode_buttons["fixed"].clicked()
                    self.assertFalse(sw.save_btn.get_sensitive())
                    self.assertEqual(sw.save_btn.get_label(), "Save (fix plan first)")
                    self.assertTrue(sw.goals_error_box.get_visible())
                    self.assertTrue(sw.goals_error_lbl.get_visible())
                    self.assertIn("Plan short by", sw.goals_status_pill.get_text())
                    sw.close_window()
            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()
