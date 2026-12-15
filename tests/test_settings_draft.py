"""Headless unit tests for SettingsDraft configuration roundtrip and clamping."""

import unittest

from xattendo_widget.models import UserConfig
from xattendo_widget.ui.settings.draft import SettingsDraft


class TestSettingsDraft(unittest.TestCase):
    def test_from_config_clamps_and_isolates_collections(self):
        cfg = UserConfig(
            pill_display_mode="invalid",
            browser_preference="unknown",
            period_target_hours=12.0,
            manual_daily_target_minutes=5,
            manual_daily_targets={0: 240},
            date_daily_targets={"2026-11-28": 300},
            off_weekdays=[5],
            skipped_dates=["2026-11-29"],
            unskipped_dates=["2026-11-30"],
            idle_overlay_color="not-a-hex",
            idle_overlay_opacity=5.0,
            idle_overlay_size_pct=2,
            idle_overlay_pos_x=-1.0,
            idle_overlay_pos_y=2.0,
            sound_preset="bad",
            sound_volume=250,
        )
        draft = SettingsDraft.from_config(cfg)
        self.assertEqual(draft.pill_mode, "hms")
        self.assertEqual(draft.browser_pref, "auto")
        self.assertGreaterEqual(draft.period_target_hours, 30.0)
        self.assertEqual(draft.manual_default_minutes, 15)
        self.assertEqual(
            (
                draft.idle_overlay_color
                if hasattr(draft, "idle_overlay_color")
                else draft.overlay_color
            ),
            "#ef4444",
        )
        self.assertLessEqual(draft.overlay_opacity, 1.0)
        self.assertGreaterEqual(draft.overlay_size_pct, 10)
        self.assertEqual(draft.overlay_pos_x, 0.0)
        self.assertEqual(draft.overlay_pos_y, 1.0)
        self.assertEqual(draft.sound_preset, "soft_chime")
        self.assertEqual(draft.sound_volume, 100)

        # Mutating draft collections must not mutate original config
        draft.off_weekdays.append(6)
        draft.manual_daily_targets[1] = 180
        self.assertEqual(cfg.off_weekdays, [5])
        self.assertNotIn(1, cfg.manual_daily_targets)

    def test_apply_to_config_persists_valid_values(self):
        cfg = UserConfig()
        draft = SettingsDraft(
            pill_mode="hours",
            browser_pref="firefox",
            period_start_weekday=1,
            period_target_hours=45.0,
            manual_enabled=True,
            manual_default_minutes=360,
            manual_daily_targets={2: 300},
            date_daily_targets={"2026-12-01": 420},
            off_weekdays=[6, 5, 6],
            skipped_dates=["2026-12-02", "2026-12-02"],
            unskipped_dates=["2026-12-03"],
            overlay_color="#38BDF8",
            overlay_opacity=0.45,
            overlay_size_pct=75,
            overlay_pos_x=0.5,
            overlay_pos_y=0.25,
            sound_preset="warm_bell",
            sound_volume=80,
        )
        draft.apply_to_config(cfg)
        self.assertEqual(cfg.pill_display_mode, "hours")
        self.assertEqual(cfg.browser_preference, "firefox")
        self.assertEqual(cfg.period_start_weekday, 1)
        self.assertEqual(cfg.period_target_hours, 45.0)
        self.assertTrue(cfg.manual_daily_target_enabled)
        self.assertEqual(cfg.manual_daily_target_minutes, 360)
        self.assertEqual(cfg.off_weekdays, [5, 6])
        self.assertEqual(cfg.skipped_dates, ["2026-12-02"])
        self.assertEqual(cfg.idle_overlay_color, "#38bdf8")
        self.assertAlmostEqual(cfg.idle_overlay_opacity, 0.45, places=2)
        self.assertEqual(cfg.idle_overlay_size_pct, 75)
        self.assertEqual(cfg.sound_preset, "warm_bell")
        self.assertEqual(cfg.sound_volume, 80)
