"""Unit tests for core formatting, period bounds, and attendance metric calculations."""

import datetime
import unittest
from unittest.mock import patch

from xattendo_widget.core.calculator import (
    attendo_period_bounds,
    build_attendo_day_slots,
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
        # Both Intra gross (7.28h) AND Attendo live estimate (7.25h, gross including locks!)
        # must NEVER inflate today's net with locked time.
        linked.intra_today_seconds = 7.28 * 3600.0
        linked.attendo_live_seconds = 7.25 * 3600.0
        # Attendo official recorded `todayHours` (2.0h net from closed sessions) + live session (0.5h net)
        linked.attendo_recorded_today_seconds = 2.0 * 3600.0
        local.current_session = type(local.current_session)(
            host=local.current_session.host,
            session_id=local.current_session.session_id,
            start_ts=local.current_session.start_ts,
            end_ts=local.current_session.end_ts,
            live=True,
            locked_now=False,
            gross_sec=1.5 * 3600.0,
            locked_sec=1.0 * 3600.0,
            net_sec=0.5 * 3600.0,
            lock_count=1,
            intervals=[],
        )
        local.today = type(local.today)(
            net_seconds=0.5 * 3600.0,
            locked_seconds=1.0 * 3600.0,
            gross_seconds=1.5 * 3600.0,
            sessions=1,
        )
        net, gross, locked = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at
        )
        self.assertAlmostEqual(net / 3600.0, 2.5, places=2)
        self.assertAlmostEqual(locked / 3600.0, 1.0, places=2)
        self.assertAlmostEqual(gross / 3600.0, 3.5, places=2)

        # Locked ticking: even when attendo_live_seconds ticks up by +300s while locked,
        # net stays completely paused because cur.net_sec did not increase
        linked.attendo_live_seconds = 7.25 * 3600.0 + 300.0
        local.today = type(local.today)(
            net_seconds=0.5 * 3600.0,
            locked_seconds=1.0 * 3600.0 + 300.0,
            gross_seconds=1.5 * 3600.0 + 300.0,
            sessions=1,
        )
        net_locked, _g_locked, locked_after = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at + 300.0
        )
        self.assertAlmostEqual(net_locked, net, places=2)
        self.assertAlmostEqual(locked_after - locked, 300.0, places=2)

        # Calibrated today uses baseline + local unlocked time exclusively
        local.today_calibrated = True
        local.today = type(local.today)(
            net_seconds=4.25 * 3600.0,
            locked_seconds=0.25 * 3600.0,
            gross_seconds=4.50 * 3600.0,
            sessions=1,
        )
        net_cal, gross_cal, locked_cal = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at + 120.0
        )
        self.assertAlmostEqual(net_cal, 4.25 * 3600.0, places=2)
        self.assertAlmostEqual(gross_cal, 4.50 * 3600.0, places=2)
        self.assertAlmostEqual(locked_cal, 0.25 * 3600.0, places=2)
        local.today_calibrated = False

        # When local ledger has all sessions (e.g. 6.5h net > recorded 2.0h + cur 0.5h), local_net wins
        local.today = type(local.today)(
            net_seconds=6.5 * 3600.0,
            locked_seconds=1.0 * 3600.0,
            gross_seconds=7.5 * 3600.0,
            sessions=3,
        )
        net_loc, gross_loc, _l_loc = compute_effective_today_metrics(
            local, linked, now_ts=linked.fetched_at
        )
        self.assertAlmostEqual(net_loc, 6.5 * 3600.0, places=2)
        self.assertGreaterEqual(gross_loc, net_loc + 1.0 * 3600.0)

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

    def test_build_attendo_day_slots_with_gaps_and_uncounted_bonus_days(self):
        # Exact Dec 11-13 + skip Dec 14-18 + Dec 19 (0h, counted) + Dec 20 (today) case
        # Plus an uncounted bonus day (Dec 16, 2h, counted=False) that must stay outside the 7 bars
        local, _ = build_simulated_local_and_linked("unlinked")
        linked = LinkedAccountsState(
            attendo_linked=True,
            target_hours=30.0,
            current_period=AttendancePeriod(
                label="Current period",
                start="2026-12-11",
                end="2026-12-19",
                total=16.6,
                days=[
                    AttendanceDay("2026-12-11", 4.12, True),  # Fri
                    AttendanceDay("2026-12-12", 9.05, True),  # Sat
                    AttendanceDay("2026-12-13", 1.40, True),  # Sun
                    AttendanceDay("2026-12-16", 2.00, False),  # Wed (uncounted bonus day)
                    AttendanceDay("2026-12-19", 0.0, True),  # Sat (meals only, 0h counted)
                ],
            ),
        )
        slots, cur_day = build_attendo_day_slots(
            local=local,
            linked=linked,
            today_net_sec=5 * 3600 + 13 * 60,
            today_done=True,
            today_date=datetime.date(2026, 12, 20),  # Sun
        )
        self.assertEqual(len(slots), 7)
        self.assertEqual(cur_day, 5)
        # Real weekdays: Fri(4), Sat(5), Sun(6), Sat(5), Sun(6), None(D6), None(D7)
        self.assertEqual([s.weekday for s in slots], [4, 5, 6, 5, 6, None, None])
        self.assertEqual(
            [s.date for s in slots],
            [
                "2026-12-11",
                "2026-12-12",
                "2026-12-13",
                "2026-12-19",
                "2026-12-20",
                "",
                "",
            ],
        )
        self.assertEqual(
            [s.counted for s in slots], [True, True, True, True, True, False, False]
        )
        self.assertEqual(
            [s.is_today for s in slots],
            [False, False, False, False, True, False, False],
        )
        self.assertEqual(
            [s.is_future for s in slots],
            [False, False, False, False, False, True, True],
        )
        self.assertAlmostEqual(slots[3].hours, 0.0, places=2)
        self.assertAlmostEqual(slots[4].hours, 5.217, places=2)
        self.assertIsNone(slots[5].hours)
        self.assertIsNone(slots[6].hours)

        # Fresh Day 1 synthesized period (empty days) -> Today in slot 0, D2..D7 open
        linked_day1 = LinkedAccountsState(
            attendo_linked=True,
            target_hours=30.0,
            current_period=AttendancePeriod(
                label="Current period",
                start="2026-12-20",
                end="2026-12-26",
                total=0.0,
                days=[],
            ),
        )
        slots_d1, cur_d1 = build_attendo_day_slots(
            local=local,
            linked=linked_day1,
            today_net_sec=1800.0,
            today_done=False,
            today_date=datetime.date(2026, 12, 20),
        )
        self.assertEqual(cur_d1, 1)
        self.assertEqual([s.weekday for s in slots_d1], [6, None, None, None, None, None, None])
        self.assertEqual(slots_d1[0].date, "2026-12-20")
        self.assertTrue(slots_d1[0].is_today)
        self.assertIsNone(slots_d1[1].hours)
