"""Boundary unit tests for extracted core calculation submodules."""

import unittest

from xattendo_widget.core.goals_planner import compute_period_goals_plan
from xattendo_widget.core.period import clip_and_merge_intervals, resolve_period_bounds
from xattendo_widget.core.scheduling import can_add_off_day, is_date_skipped
from xattendo_widget.core.simulation import build_simulated_local_and_linked
from xattendo_widget.models import AttendanceDay, AttendancePeriod, LinkedAccountsState


class TestCoreBoundaries(unittest.TestCase):
    def test_clip_and_merge_overlapping_and_inverted_intervals(self):
        merged = clip_and_merge_intervals(
            [(100.0, 200.0), (150.0, 300.0), (50.0, 40.0), (500.0, 600.0)],
            120.0,
            550.0,
        )
        self.assertEqual(merged, [(120.0, 300.0), (500.0, 550.0)])

    def test_resolve_period_bounds_fallback_and_cached(self):
        import datetime

        now_dt = datetime.datetime(2026, 11, 25, 12, 0, tzinfo=datetime.timezone.utc)
        self.assertEqual(
            resolve_period_bounds(
                now_dt, cached_period_start="2026-11-23", cached_period_end="2026-11-29"
            ),
            (datetime.date(2026, 11, 23), datetime.date(2026, 11, 29)),
        )
        start, end = resolve_period_bounds(now_dt, period_start_weekday=0)
        self.assertEqual((end - start).days, 6)

    def test_all_simulation_modes_produce_consistent_snapshots(self):
        for mode in ("active", "locked", "done", "unlinked", "update", "idle"):
            local, linked = build_simulated_local_and_linked(mode)
            self.assertIsNotNone(local.current_session)
            if mode == "unlinked":
                self.assertFalse(linked.attendo_linked)
                self.assertFalse(linked.intra_linked)
            else:
                self.assertTrue(linked.attendo_linked)

    def test_unskipped_dates_override_weekly_off_days(self):
        import datetime

        sat = datetime.date(2026, 11, 28)
        self.assertTrue(
            is_date_skipped(
                sat, off_weekdays={5}, skipped_dates=set(), unskipped_dates=set()
            )
        )
        self.assertFalse(
            is_date_skipped(
                sat,
                off_weekdays={5},
                skipped_dates=set(),
                unskipped_dates={"2026-11-28"},
            )
        )

    def test_goals_planner_invalid_reasons_and_shortfall(self):
        local, linked = build_simulated_local_and_linked("unlinked")
        # All 7 days marked off with remaining hours -> no_working_days
        no_work = compute_period_goals_plan(
            local=local,
            linked=linked,
            today_net_sec=0.0,
            fallback_target_hours=40.0,
            today_iso="2026-11-23",
            off_weekdays=list(range(7)),
        )
        self.assertFalse(no_work.is_valid)
        self.assertEqual(no_work.invalid_reason, "no_working_days")

        # Fixed 1h/day across 7 days -> shortfall against 30h minimum
        short = compute_period_goals_plan(
            local=local,
            linked=linked,
            today_net_sec=0.0,
            fallback_target_hours=30.0,
            today_iso="2026-11-23",
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=60,
        )
        self.assertFalse(short.is_valid)
        self.assertEqual(short.invalid_reason, "shortfall")

        # Weekly off limit blocks adding more than max_weekly_off_days
        linked_40 = LinkedAccountsState(
            attendo_linked=True,
            target_hours=40.0,
            current_period=AttendancePeriod(
                label="Current",
                start="2026-11-23",
                end="2026-11-29",
                total=0.0,
                days=[AttendanceDay(date="2026-11-23", hours=0.0, counted=False)],
            ),
        )
        ok, reason, _, _ = can_add_off_day(
            local=local,
            linked=linked_40,
            fallback_target_hours=40.0,
            today_iso="2026-11-23",
            off_weekdays=[0, 1, 2, 3, 4],
            add_weekday=5,
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "weekly_limit")
