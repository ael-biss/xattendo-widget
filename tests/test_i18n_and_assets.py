"""Unit tests for asset existence/palettes and i18n parity/RTL helpers."""

import datetime
import os
import unittest

from xattendo_widget.constants import (
    ALERT_ICON_PATH,
    AUTHOR_AVATAR_PATH,
    DEFAULT_ICON_PATH,
    DONE_ICON_PATH,
    PIN_ICON_PATH,
    RELOAD_ICON_PATH,
)
from xattendo_widget.core.calculator import (
    build_simulated_local_and_linked,
    campus_today,
    compute_current_period_day,
)
from xattendo_widget.i18n import (
    STRINGS,
    format_date,
    format_short_date,
    is_rtl,
    normalize_lang,
    tr,
)


class TestI18nAndAssets(unittest.TestCase):
    def test_assets_exist_and_palettes_distinct(self):
        for path in (
            DEFAULT_ICON_PATH,
            DONE_ICON_PATH,
            ALERT_ICON_PATH,
            PIN_ICON_PATH,
            RELOAD_ICON_PATH,
            AUTHOR_AVATAR_PATH,
        ):
            self.assertTrue(os.path.exists(path), f"{path} missing")

        with open(AUTHOR_AVATAR_PATH, "rb") as f:
            self.assertTrue(f.read(8).startswith(b"\x89PNG\r\n\x1a\n"))

        with open(DEFAULT_ICON_PATH, "r", encoding="utf-8") as f:
            default_svg = f.read()
        with open(DONE_ICON_PATH, "r", encoding="utf-8") as f:
            done_svg = f.read()
        with open(ALERT_ICON_PATH, "r", encoding="utf-8") as f:
            alert_svg = f.read()

        self.assertIn("#3b82f6", default_svg)
        self.assertIn("#10b981", done_svg)
        self.assertNotIn("#3b82f6", done_svg)
        self.assertIn("#ef4444", alert_svg)
        self.assertNotIn("#3b82f6", alert_svg)

    def test_i18n_parity_and_rtl(self):
        en_keys = set(STRINGS["en"].keys())
        self.assertEqual(en_keys, set(STRINGS["fr"].keys()))
        self.assertEqual(en_keys, set(STRINGS["ar"].keys()))
        self.assertFalse(is_rtl("en"))
        self.assertTrue(is_rtl("ar"))
        self.assertEqual(normalize_lang("FR"), "fr")
        self.assertEqual(tr("en", "logtime_title"), "Logtime")
        self.assertTrue(len(format_date(campus_today(), "ar")) > 0)
        for lang_code in ("en", "fr", "ar"):
            self.assertTrue(
                len(format_short_date(datetime.date(2026, 11, 28), lang_code)) > 3
            )

        # Current period day helper: linked vs unlinked
        local_d, linked_d = build_simulated_local_and_linked("active")
        self.assertEqual(compute_current_period_day(local_d, linked_d), (4, 7, False))
        local_done, linked_done = build_simulated_local_and_linked("done")
        self.assertEqual(
            compute_current_period_day(local_done, linked_done), (5, 7, False)
        )
        local_u, _ = build_simulated_local_and_linked("unlinked")
        local_u.period_start = "2026-11-26"
        self.assertEqual(
            compute_current_period_day(local_u, None, today_iso="2026-11-28"),
            (3, 7, False),
        )
