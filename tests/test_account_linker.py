"""Unit tests for Attendo and 42 Intra parsers and account fusion."""

import datetime
import json
import unittest

from xattendo_widget.core.calculator import (
    build_simulated_local_and_linked,
    calculate_daily_average_target,
    campus_today,
    compute_current_period_day,
    merge_period_progress,
)
from xattendo_widget.models import AttendanceDay, AttendancePeriod, LinkedAccountsState
from xattendo_widget.services.session_tracker import SessionTracker
from xattendo_widget.services.account_linker import (
    has_intra_session_cookie,
    is_attendo_login_uri,
    is_signed_in_intra_uri,
    parse_attendo_profile_html,
    parse_intra_locations_json,
)


class TestAccountLinker(unittest.TestCase):
    def test_attendo_and_intra_parsers_and_fusion(self):
        rsc_payload = json.dumps(
            [
                1,
                (
                    '{"login":"ael-biss","todayHoursEstimation":"03:36","todayHours":null,'
                    '"periods":['
                    '{"weekStart":"2026-11-19","weekEnd":"2026-11-25","total":15.0,'
                    '"daily":[{"date":"2026-11-19","hours":7.0,"counted":true},'
                    '{"date":"2026-11-20","hours":8.0,"counted":true}]}'
                    "]}"
                ),
            ]
        )
        html = (
            "<html><body>"
            "<p>Attendance target 30h per counted-day period</p>"
            f"<script>self.__next_f.push({rsc_payload})</script>"
            "</body></html>"
        )
        parsed = parse_attendo_profile_html(html)
        self.assertEqual(parsed.login, "ael-biss")
        self.assertEqual(parsed.target_hours, 30.0)
        self.assertEqual(parsed.current.total, 15.0)
        self.assertEqual(parsed.current.counted_days, 2)

        intra = parse_intra_locations_json({"2026-11-22": "04:30:38"})
        self.assertEqual(intra["2026-11-22"], 4 * 3600 + 30 * 60 + 38)

        _local, linked = build_simulated_local_and_linked("active")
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

    def test_per_user_attendo_parser_and_no_local_period_leakage(self):
        # 1. Descending-order & duplicated periods, ISO timestamp dates, Sat-Fri student period
        rsc_payload = json.dumps(
            [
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
                    "]},"
                    '{"weekStart":"2026-11-28","weekEnd":"2026-12-04","total":2.0,'
                    '"daily":[{"date":"2026-11-28","hours":2.0,"counted":false}]}'
                    "]}"
                ),
            ]
        )
        html = f"<html><body><script>self.__next_f.push({rsc_payload})</script></body></html>"
        parsed = parse_attendo_profile_html(html, today_iso="2026-11-28")
        self.assertEqual(parsed.login, "other-student")
        self.assertIsNotNone(parsed.current)
        self.assertEqual(parsed.current.start, "2026-11-28")
        self.assertEqual(parsed.current.end, "2026-12-04")
        self.assertIsNotNone(parsed.previous)
        self.assertEqual(parsed.previous.start, "2026-11-21")

        # 2. Completed 7/7 period ending yesterday -> synthesizes new Day 1 period
        rsc_completed = json.dumps(
            [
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
                    "]}"
                    "]}"
                ),
            ]
        )
        html_completed = f"<html><body><script>self.__next_f.push({rsc_completed})</script></body></html>"
        parsed_day1 = parse_attendo_profile_html(html_completed, today_iso="2026-11-28")
        self.assertIsNotNone(parsed_day1.current)
        self.assertEqual(
            (parsed_day1.current.start, parsed_day1.current.end),
            ("2026-11-28", "2026-12-04"),
        )
        self.assertEqual(parsed_day1.current.total, 0.0)
        self.assertEqual(parsed_day1.current.days, [])
        self.assertIsNotNone(parsed_day1.previous)
        self.assertEqual(parsed_day1.previous.start, "2026-11-21")

        # 2b. Completed 7/7 period with multi-day absence -> new period starts on today (first active day)
        parsed_after_gap = parse_attendo_profile_html(
            html_completed, today_iso="2026-12-03"
        )
        self.assertIsNotNone(parsed_after_gap.current)
        self.assertEqual(parsed_after_gap.current.start, "2026-12-03")
        self.assertEqual(parsed_after_gap.current.end, "2026-12-09")
        self.assertEqual(parsed_after_gap.current.days, [])
        self.assertEqual(parsed_after_gap.current.total, 0.0)

        # 3. Completed 7/7 period where today IS Day 7 -> retains as current
        parsed_day7 = parse_attendo_profile_html(html_completed, today_iso="2026-11-27")
        self.assertIsNotNone(parsed_day7.current)
        self.assertEqual(parsed_day7.current.start, "2026-11-21")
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
            today_iso="2026-11-28",
        )
        self.assertEqual((s_str, e_str), ("2026-11-28", "2026-12-04"))
        self.assertAlmostEqual(p_net / 3600.0, 2.0, places=2)
        self.assertAlmostEqual(left_h, 28.0, places=2)
        self.assertAlmostEqual(pct, (2.0 / 30.0) * 100.0, places=1)

        # 5. Daily average target & current period day for synthesized Day 1, freeze day, and custom period_bounds
        local, _ = build_simulated_local_and_linked("unlinked")
        d_day1 = calculate_daily_average_target(
            local, linked_day1, 2.0 * 3600.0, today_iso="2026-11-28"
        )
        self.assertEqual(d_day1.remaining_days, 7)
        self.assertAlmostEqual(
            d_day1.daily_target_seconds, (30.0 / 7.0) * 3600.0, places=1
        )
        self.assertEqual(
            compute_current_period_day(local, linked_day1, today_iso="2026-11-28"),
            (1, 7, False),
        )

        # Uncounted freeze day mid-period: 2 counted days before today -> Day 3 of 7, 5 remaining days
        linked_freeze = LinkedAccountsState(
            attendo_linked=True,
            target_hours=30.0,
            current_period=AttendancePeriod(
                "Current period",
                "2026-11-21",
                "2026-11-27",
                10.0,
                [
                    AttendanceDay("2026-11-21", 5.0, True),
                    AttendanceDay("2026-11-22", 0.0, False),
                    AttendanceDay("2026-11-23", 5.0, True),
                ],
            ),
        )
        d_freeze = calculate_daily_average_target(
            local, linked_freeze, 1.0 * 3600.0, today_iso="2026-11-24"
        )
        self.assertEqual(d_freeze.remaining_days, 5)
        self.assertAlmostEqual(d_freeze.remaining_period_hours, 20.0, places=2)
        self.assertEqual(
            compute_current_period_day(local, linked_freeze, today_iso="2026-11-24"),
            (3, 7, False),
        )

        # SessionTracker._build_snapshot honors custom period_bounds
        now_dt = datetime.datetime(2026, 11, 28, 14, 0, 0, tzinfo=datetime.timezone.utc)
        snap_custom = SessionTracker._build_snapshot(
            sessions={},
            baselines={},
            current_key=None,
            now_ts=now_dt.timestamp(),
            period_bounds=(datetime.date(2026, 11, 28), datetime.date(2026, 12, 4)),
        )
        self.assertEqual(
            (snap_custom.period_start, snap_custom.period_end),
            ("2026-11-28", "2026-12-04"),
        )

    def test_browserless_uri_and_session_helpers(self):
        self.assertTrue(is_signed_in_intra_uri("https://profile-v3.intra.42.fr/"))
        self.assertTrue(
            is_signed_in_intra_uri("https://profile-v3.intra.42.fr/users/ael-biss")
        )
        self.assertTrue(is_signed_in_intra_uri("https://profile.intra.42.fr/"))
        self.assertTrue(is_signed_in_intra_uri("https://projects.intra.42.fr/"))

        self.assertFalse(is_signed_in_intra_uri("https://signin.intra.42.fr/"))
        self.assertFalse(
            is_signed_in_intra_uri(
                "https://auth.42.fr/auth/realms/students-42/protocol/openid-connect/auth"
            )
        )
        self.assertFalse(is_signed_in_intra_uri("https://api.intra.42.fr/v2/me"))
        self.assertFalse(
            is_signed_in_intra_uri("https://profile.intra.42.fr/users/sign_in")
        )
        self.assertFalse(
            is_signed_in_intra_uri(
                "https://profile.intra.42.fr/users/auth/keycloak_student/callback"
            )
        )
        self.assertFalse(
            is_signed_in_intra_uri("https://attendo.1337.ma/students/profile")
        )

        self.assertTrue(is_attendo_login_uri("https://attendo.1337.ma/students/login"))
        self.assertTrue(
            is_attendo_login_uri(
                "https://attendo.1337.ma/students/login?next=/students/profile"
            )
        )
        self.assertFalse(
            is_attendo_login_uri("https://attendo.1337.ma/students/profile")
        )
        self.assertFalse(is_attendo_login_uri("https://profile-v3.intra.42.fr/"))

        self.assertTrue(
            has_intra_session_cookie([("_intra_42_session_production", "abc123")])
        )
        self.assertFalse(
            has_intra_session_cookie([("_intra_42_session_production", "")])
        )
        self.assertFalse(has_intra_session_cookie([("cf_clearance", "xyz")]))
