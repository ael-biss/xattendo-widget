"""Unit tests for core formatting, period bounds, and attendance metric calculations."""

import datetime
import unittest
from unittest.mock import patch

from xattendo_widget.core.calculator import (
    attendo_period_bounds,
    build_day_active_segments,
    build_simulated_local_and_linked,
    calculate_daily_average_target,
    calculate_expected_recorded_hours,
    calculate_goal_progress,
    campus_today,
    clip_and_merge_intervals,
    compute_effective_today_metrics,
    format_compact_hours,
    format_dec_hours,
    format_eta_clock,
    format_hm,
    format_hms,
    merge_period_progress,
    resolve_effective_period_target,
    resolve_period_bounds,
)
from xattendo_widget.models import AttendanceDay, AttendancePeriod, LinkedAccountsState


class TestCoreCalculator(unittest.TestCase):
    def test_duration_formatting(self):
        self.assertEqual(format_hm(None), "—")
        self.assertEqual(format_hm(0), "0m")
        self.assertEqual(format_hm(14 * 60), "14m")
        self.assertEqual(format_hm(5 * 3600 + 12 * 60 + 45), "5h 12m")
        self.assertEqual(format_compact_hours(0.23 * 3600), "13m")
        self.assertEqual(format_compact_hours(0.46 * 3600), "27m")
        self.assertEqual(format_compact_hours(3 * 3600 + 36 * 60), "3h 36m")
        self.assertEqual(format_compact_hours(7 * 3600), "7h")
        self.assertEqual(format_dec_hours(0.23 * 3600), "13m")
        self.assertEqual(format_dec_hours(3 * 3600 + 36 * 60), "3.60h")
        self.assertEqual(format_hms(None), "--:--:--")
        self.assertEqual(format_hms(3661), "01:01:01")

    def test_compute_effective_today_metrics(self):
        local, linked = build_simulated_local_and_linked("active")
        # Simulate morning hours: Intra has 7.28h gross, local tracker only saw 4.51h gross, 1.03h locked
        linked.intra_today_seconds = 7.28 * 3600.0
        local.today = type(local.today)(
            net_seconds=3.48 * 3600.0,
            locked_seconds=1.03 * 3600.0,
            gross_seconds=4.51 * 3600.0,
            sessions=1,
        )
        net, gross, locked = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at
        )
        self.assertAlmostEqual(gross / 3600.0, 7.28, places=2)
        self.assertAlmostEqual(locked / 3600.0, 1.03, places=2)
        self.assertAlmostEqual(net / 3600.0, 6.25, places=2)

        # Active ticking (+30s advances net & gross by 30s)
        net2, gross2, locked2 = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at + 30.0
        )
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
        net3, _g3, locked3 = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at + 30.0
        )
        self.assertAlmostEqual(net3, net, places=2)
        self.assertAlmostEqual(locked3 - locked, 30.0, places=2)

        # Attendo-only fallback when Intra is unlinked
        linked.intra_linked = False
        linked.intra_today_seconds = None
        linked.attendo_recorded_today_seconds = 6 * 3600.0
        linked.attendo_live_seconds = None
        net_att, gross_att, _l_att = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at
        )
        self.assertEqual(net_att, 6 * 3600.0)
        self.assertGreaterEqual(gross_att, net_att + locked3)

        # Unlinked fallback uses local tracker directly
        net_u, gross_u, locked_u = compute_effective_today_metrics(local, None)
        self.assertEqual(net_u, local.today.net_seconds)
        self.assertEqual(gross_u, local.today.gross_seconds)
        self.assertEqual(locked_u, local.today.locked_seconds)

    def test_calculate_daily_average_target(self):
        # 24h prior across 4/7 days, 30h target -> 6h / 3d = 2.0h daily target
        local, linked = build_simulated_local_and_linked("done")
        day_after_4 = (
            datetime.date.fromisoformat(linked.current_period.start)
            + datetime.timedelta(days=4)
        ).isoformat()

        d_half = calculate_daily_average_target(
            local, linked, 1.0 * 3600.0, today_iso=day_after_4
        )
        self.assertAlmostEqual(d_half.remaining_period_hours, 6.0, places=2)
        self.assertEqual(d_half.remaining_days, 3)
        self.assertAlmostEqual(d_half.daily_target_seconds, 2.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_half.remaining_today_seconds, 1.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_half.fraction, 0.5, places=2)
        self.assertFalse(d_half.done)

        d_done = calculate_daily_average_target(
            local, linked, 2.0 * 3600.0, today_iso=day_after_4
        )
        self.assertEqual(d_done.remaining_today_seconds, 0.0)
        self.assertEqual(d_done.fraction, 1.0)
        self.assertTrue(d_done.done)

        # 18h prior across 3/7 days, 30h target -> 12h / 4d = 3.0h daily target
        local_a, linked_a = build_simulated_local_and_linked("active")
        today_iso = campus_today().isoformat()
        d_act = calculate_daily_average_target(
            local_a, linked_a, 2.1 * 3600.0, today_iso=today_iso
        )
        self.assertAlmostEqual(d_act.remaining_period_hours, 12.0, places=2)
        self.assertEqual(d_act.remaining_days, 4)
        self.assertAlmostEqual(d_act.daily_target_seconds, 3.0 * 3600.0, places=1)
        self.assertAlmostEqual(d_act.fraction, 0.7, places=2)
        self.assertFalse(d_act.done)

        # Target < 30h is clamped to 30h hard floor; 30h prior -> done=True immediately
        linked.target_hours = 24.0
        d_clamped = calculate_daily_average_target(
            local, linked, 0.0, today_iso=day_after_4
        )
        self.assertAlmostEqual(d_clamped.remaining_period_hours, 6.0, places=2)
        self.assertFalse(d_clamped.done)

        linked.current_period = AttendancePeriod(
            label="Current period",
            start=linked.current_period.start,
            end=linked.current_period.end,
            total=30.0,
            days=[
                *linked.current_period.days[:-1],
                AttendanceDay(linked.current_period.days[-1].date, 12.0, True),
            ],
        )
        d_full = calculate_daily_average_target(
            local, linked, 0.0, today_iso=day_after_4
        )
        self.assertEqual(d_full.daily_target_seconds, 0.0)
        self.assertEqual(d_full.fraction, 1.0)
        self.assertTrue(d_full.done)

        # Unlinked fallback
        local_u, _ = build_simulated_local_and_linked("unlinked")
        d_unlinked = calculate_daily_average_target(
            local_u, None, 2.0 * 3600.0, fallback_target_hours=30.0
        )
        self.assertGreater(d_unlinked.daily_target_seconds, 0.0)
        self.assertFalse(d_unlinked.done)

    def test_eta_and_day_active_segments(self):
        # 14:00 + 2h 49m = 16:49
        now_dt = datetime.datetime(2026, 11, 22, 14, 0, 0, tzinfo=datetime.timezone.utc)
        eta = format_eta_clock(now_dt.timestamp(), 2 * 3600 + 49 * 60)
        self.assertEqual(eta, "16:49")

        local, _ = build_simulated_local_and_linked("active", now_ts=now_dt.timestamp())
        w_start, w_end, segs, ts = build_day_active_segments(
            local, now_ts=now_dt.timestamp()
        )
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
        self.assertEqual(start_d.isoformat(), "2026-11-16")
        self.assertEqual(end_d.isoformat(), "2026-11-22")

        # Explicit Thu-Wed (weekday=3)
        start_thu, end_wed = attendo_period_bounds(dt, start_weekday=3)
        self.assertEqual(start_thu.isoformat(), "2026-11-19")
        self.assertEqual(end_wed.isoformat(), "2026-11-25")

        # Explicit Sat-Fri (weekday=5)
        start_sat, end_fri = attendo_period_bounds(dt, start_weekday=5)
        self.assertEqual(start_sat.isoformat(), "2026-11-21")
        self.assertEqual(end_fri.isoformat(), "2026-11-27")

        # Priority 1: Live Attendo current_period overrides fallback weekday and cache
        linked_sat = LinkedAccountsState(
            attendo_linked=True,
            current_period=AttendancePeriod(
                "Current period", "2026-11-21", "2026-11-27", 6.0, []
            ),
        )
        r_s, r_e = resolve_period_bounds(
            now_dt=dt,
            linked=linked_sat,
            period_start_weekday=3,
            cached_period_start="2026-11-19",
            cached_period_end="2026-11-25",
        )
        self.assertEqual(
            (r_s.isoformat(), r_e.isoformat()), ("2026-11-21", "2026-11-27")
        )

        # Priority 2: Derived from live previous_period when current_period is None
        linked_prev = LinkedAccountsState(
            attendo_linked=True,
            current_period=None,
            previous_period=AttendancePeriod(
                "Previous period", "2026-11-14", "2026-11-20", 30.0, []
            ),
        )
        r_s2, r_e2 = resolve_period_bounds(now_dt=dt, linked=linked_prev)
        self.assertEqual(
            (r_s2.isoformat(), r_e2.isoformat()), ("2026-11-21", "2026-11-27")
        )

        # Priority 3: Explicit period_start_weekday when unlinked
        r_s3, r_e3 = resolve_period_bounds(
            now_dt=dt,
            linked=None,
            period_start_weekday=5,
            cached_period_start="2026-11-19",
            cached_period_end="2026-11-25",
        )
        self.assertEqual(
            (r_s3.isoformat(), r_e3.isoformat()), ("2026-11-21", "2026-11-27")
        )

        # Priority 4: Cached Attendo period (both inside and advancing past cached_end)
        r_s4, r_e4 = resolve_period_bounds(
            now_dt=dt,
            linked=None,
            period_start_weekday=None,
            cached_period_start="2026-11-21",
            cached_period_end="2026-11-27",
        )
        self.assertEqual(
            (r_s4.isoformat(), r_e4.isoformat()), ("2026-11-21", "2026-11-27")
        )

        dt_next = datetime.datetime(2026, 11, 29, 12, 0, 0)
        r_s5, r_e5 = resolve_period_bounds(
            now_dt=dt_next,
            linked=None,
            period_start_weekday=None,
            cached_period_start="2026-11-21",
            cached_period_end="2026-11-27",
        )
        self.assertEqual(
            (r_s5.isoformat(), r_e5.isoformat()), ("2026-11-28", "2026-12-04")
        )

        # Priority 5: Neutral Mon-Sun fallback
        r_s6, r_e6 = resolve_period_bounds(now_dt=dt, linked=None)
        self.assertEqual(
            (r_s6.isoformat(), r_e6.isoformat()), ("2026-11-16", "2026-11-22")
        )

    def test_goal_rounding_and_clip(self):
        p = calculate_goal_progress(6 * 3600 + 35 * 60, 7 * 3600)
        self.assertTrue(p.reached)
        self.assertEqual(calculate_expected_recorded_hours(5 * 3600 + 35 * 60), 6)
        self.assertEqual(
            clip_and_merge_intervals([(90, 150), (140, 220)], 100, 200), [(100, 200)]
        )
