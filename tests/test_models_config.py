"""Unit tests for UserConfig serialization, clamping, and color parsing."""

import os
import tempfile
import unittest

from xattendo_widget.models import UserConfig, normalize_hex_color, parse_hex_color
from xattendo_widget.services.config_service import ConfigService


class TestModelsConfig(unittest.TestCase):
    def test_config_roundtrip_and_clamping(self):
        cfg = UserConfig(
            refresh_interval_seconds=90,
            pill_display_mode="hours",
            browser_preference="brave",
            period_target_hours=42.0,
            intra_login="ael-biss",
            attendo_token="tok_xyz",
            show_pill_eta=False,
            idle_flash_enabled=True,
            idle_flash_seconds=185,
            idle_overlay_enabled=False,
            idle_overlay_color="#38BDF8",
            idle_overlay_opacity=0.6,
            onboarding_completed=True,
            language="fr",
            period_start_weekday=5,
            cached_period_start="2026-11-21",
            cached_period_end="2026-11-27",
        )
        restored = UserConfig.from_dict(cfg.to_dict())
        self.assertEqual(restored.refresh_interval_seconds, 90)
        self.assertEqual(restored.pill_display_mode, "hours")
        self.assertEqual(restored.browser_preference, "brave")
        self.assertEqual(restored.period_target_hours, 42.0)
        self.assertEqual(restored.intra_login, "ael-biss")
        self.assertEqual(restored.attendo_token, "tok_xyz")
        self.assertFalse(restored.show_pill_eta)
        self.assertTrue(restored.idle_flash_enabled)
        self.assertEqual(restored.idle_flash_seconds, 185)
        self.assertFalse(restored.idle_overlay_enabled)
        self.assertEqual(restored.idle_overlay_color, "#38bdf8")
        self.assertAlmostEqual(restored.idle_overlay_opacity, 0.6, places=2)
        self.assertTrue(restored.onboarding_completed)
        self.assertEqual(restored.language, "fr")
        self.assertEqual(restored.period_start_weekday, 5)
        self.assertEqual(restored.cached_period_start, "2026-11-21")
        self.assertEqual(restored.cached_period_end, "2026-11-27")
        self.assertTrue(UserConfig.from_dict({}).show_pill_eta)
        self.assertFalse(UserConfig().idle_flash_enabled)
        self.assertFalse(UserConfig.from_dict({}).idle_flash_enabled)
        self.assertEqual(UserConfig.from_dict({}).idle_flash_seconds, 270)
        self.assertTrue(UserConfig.from_dict({}).idle_overlay_enabled)
        self.assertEqual(UserConfig.from_dict({}).idle_overlay_color, "#ef4444")
        self.assertAlmostEqual(
            UserConfig.from_dict({}).idle_overlay_opacity, 0.25, places=2
        )
        self.assertFalse(UserConfig.from_dict({}).onboarding_completed)
        self.assertIsNone(UserConfig.from_dict({}).period_start_weekday)

        clamped = UserConfig.from_dict(
            {
                "refreshIntervalSeconds": 5,
                "periodTargetHours": 999,
                "pillDisplayMode": "invalid",
                "browserPreference": "safari",
                "language": "xx",
                "periodStartWeekday": True,
                "cachedPeriodStart": "not-a-date",
                "cachedPeriodEnd": "2026-11-27T12:00:00Z",
                "idleFlashSeconds": 1,
                "idleOverlayOpacity": 2.5,
                "idleOverlayColor": "red",
            }
        )
        self.assertEqual(clamped.idle_flash_seconds, 5)
        self.assertAlmostEqual(clamped.idle_overlay_opacity, 0.85, places=2)
        self.assertEqual(clamped.idle_overlay_color, "#ef4444")
        self.assertEqual(
            UserConfig.from_dict(
                {"idleFlashSeconds": 99999, "idleOverlayOpacity": 0.0}
            ).idle_flash_seconds,
            300,
        )
        self.assertAlmostEqual(
            UserConfig.from_dict({"idleOverlayOpacity": 0.0}).idle_overlay_opacity,
            0.05,
            places=2,
        )
        self.assertEqual(clamped.refresh_interval_seconds, 30)
        self.assertEqual(clamped.period_target_hours, 200.0)
        self.assertEqual(clamped.pill_display_mode, "hms")
        self.assertEqual(clamped.browser_preference, "auto")
        self.assertEqual(clamped.language, "en")
        self.assertIsNone(clamped.period_start_weekday)
        self.assertEqual(clamped.cached_period_start, "")
        self.assertEqual(clamped.cached_period_end, "2026-11-27")
        self.assertIsNone(
            UserConfig.from_dict({"periodStartWeekday": 9}).period_start_weekday
        )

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
        self.assertEqual(defaults.sound_preset, "soft_chime")

        cfg = UserConfig(
            manual_daily_target_enabled=True,
            manual_daily_target_minutes=330,
            manual_daily_targets={2: 360, 4: 240},
            off_weekdays=[6, 5, 5],
            skipped_dates=["2026-11-26"],
            skip_off_days_in_period=False,
            silence_idle_on_off_days=False,
            idle_overlay_size_pct=65,
            idle_overlay_pos_x=0.15,
            idle_overlay_pos_y=0.85,
            sound_enabled=True,
            sound_volume=75,
            sound_preset="double_beep",
        )
        restored = UserConfig.from_dict(cfg.to_dict())
        self.assertTrue(restored.manual_daily_target_enabled)
        self.assertEqual(restored.manual_daily_target_minutes, 330)
        self.assertEqual(restored.manual_daily_targets, {2: 360, 4: 240})
        self.assertEqual(restored.off_weekdays, [5, 6])
        self.assertEqual(restored.skipped_dates, ["2026-11-26"])
        self.assertFalse(restored.skip_off_days_in_period)
        self.assertFalse(restored.silence_idle_on_off_days)
        self.assertEqual(restored.idle_overlay_size_pct, 65)
        self.assertAlmostEqual(restored.idle_overlay_pos_x, 0.15, places=2)
        self.assertAlmostEqual(restored.idle_overlay_pos_y, 0.85, places=2)
        self.assertTrue(restored.sound_enabled)
        self.assertEqual(restored.sound_volume, 75)
        self.assertEqual(restored.sound_preset, "double_beep")

        clamped = UserConfig.from_dict(
            {
                "manualDailyTargetMinutes": 2,
                "manualDailyTargets": {"2": 2, "9": 300, "x": 120},
                "offWeekdays": [True, -1, 9, 2, "x"],
                "skippedDates": ["invalid", "2026-12-01T10:00:00Z"],
                "idleOverlaySizePct": 2,
                "idleOverlayPosX": -2.0,
                "idleOverlayPosY": 4.5,
                "soundVolume": 999,
                "soundPreset": "invalid_preset",
            }
        )
        self.assertEqual(clamped.manual_daily_target_minutes, 15)
        self.assertEqual(clamped.manual_daily_targets, {2: 15})
        self.assertEqual(clamped.off_weekdays, [2])
        self.assertEqual(clamped.skipped_dates, ["2026-12-01"])
        self.assertEqual(clamped.idle_overlay_size_pct, 10)
        self.assertAlmostEqual(clamped.idle_overlay_pos_x, 0.0, places=2)
        self.assertAlmostEqual(clamped.idle_overlay_pos_y, 1.0, places=2)
        self.assertEqual(clamped.sound_volume, 100)
        self.assertEqual(clamped.sound_preset, "soft_chime")
        self.assertEqual(
            UserConfig.from_dict(
                {"idleOverlaySizePct": 250, "soundVolume": -20}
            ).idle_overlay_size_pct,
            100,
        )
        self.assertEqual(UserConfig.from_dict({"soundVolume": -20}).sound_volume, 0)

    def test_idle_overlay_color_parsing(self):
        self.assertEqual(normalize_hex_color("#38BDF8"), "#38bdf8")
        self.assertEqual(normalize_hex_color("invalid"), "#ef4444")
        r, g, b = parse_hex_color("#38bdf8")
        self.assertAlmostEqual(r, 0x38 / 255.0, places=3)
        self.assertAlmostEqual(g, 0xBD / 255.0, places=3)
        self.assertAlmostEqual(b, 0xF8 / 255.0, places=3)

    def test_config_boundary_and_malformed_inputs(self):
        empty = UserConfig.from_dict({})
        self.assertEqual(empty.language, "en")
        self.assertEqual(empty.pill_display_mode, "hms")
        self.assertEqual(empty.browser_preference, "auto")

        malformed = UserConfig.from_dict(
            {
                "refreshIntervalSeconds": "not_an_int",
                "almostGoalMinutes": None,
                "periodTargetHours": "bad",
                "idleFlashSeconds": True,
                "idleOverlayOpacity": True,
                "idleOverlaySizePct": "wide",
                "idleOverlayPosX": True,
                "idleOverlayPosY": "center",
                "manualDailyTargetMinutes": False,
                "manualDailyTargets": {"0": True, "x": 100, "7": 100, "2": 3000},
                "dateDailyTargets": {
                    "bad-date": 120,
                    "2026-12-05": False,
                    "2026-12-06": 10,
                },
                "offWeekdays": [True, -1, 9, 0, 1, 2, 3, 4, 5, 6],
                "skippedDates": [123, "invalid-date", "2026-12-02T12:00:00"],
                "soundVolume": True,
                "periodStartWeekday": True,
                "cachedPeriodStart": "2026-99-99",
            }
        )
        self.assertEqual(malformed.refresh_interval_seconds, 120)
        self.assertEqual(malformed.almost_goal_minutes, 15)
        self.assertGreaterEqual(malformed.period_target_hours, 30.0)
        self.assertEqual(malformed.idle_flash_seconds, 270)
        self.assertEqual(malformed.idle_overlay_size_pct, 100)
        self.assertEqual(malformed.manual_daily_targets, {2: 1440})
        self.assertEqual(malformed.date_daily_targets, {"2026-12-06": 15})
        self.assertEqual(malformed.skipped_dates, ["2026-12-02"])
        self.assertIsNone(malformed.period_start_weekday)
        self.assertEqual(malformed.cached_period_start, "")
        # For default 40h target, at most 5 weekly off days are allowed (7 - ceil(40/24) = 5)
        self.assertEqual(len(malformed.off_weekdays), 5)
