"""Unit tests for browser cookie decryption, ordering, and embedded WebKit sync."""

import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from tests.helpers import encrypt_chromium_cookie as _encrypt_chromium_cookie
from xattendo_widget.core.calculator import campus_today
from xattendo_widget.models import UserConfig
from xattendo_widget.services.account_linker import (
    AccountLinker,
    format_cookie_header,
    parse_attendo_profile_html,
)
from xattendo_widget.services.browser_cookies import (
    _browser_order,
    _chromium_cookie_files,
    _derive_chromium_key,
    _read_chromium_db_version,
    clear_embedded_web_cookies,
    decrypt_chromium_value,
    read_attendo_tokens,
    read_embedded_attendo_tokens,
    read_embedded_intra_cookie_jar,
    read_intra_cookie_jars,
)


class TestBrowserCookies(unittest.TestCase):
    def test_chromium_cookie_decryption_v24_and_legacy(self):
        key = _derive_chromium_key(b"peanuts")
        # Legacy db_version < 24
        blob_v20 = _encrypt_chromium_cookie(b"my_secret_token")
        self.assertEqual(
            decrypt_chromium_value(blob_v20, key, db_version=20), "my_secret_token"
        )

        # Modern db_version >= 24 (32-byte host digest prefix)
        host_digest = b"A" * 32
        blob_v24 = _encrypt_chromium_cookie(host_digest + b"modern_token_123")
        self.assertEqual(
            decrypt_chromium_value(blob_v24, key, db_version=24), "modern_token_123"
        )

        # Chromium meta table version detection
        with sqlite3.connect(":memory:") as conn:
            conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
            conn.execute("INSERT INTO meta (key, value) VALUES ('version', '24')")
            self.assertEqual(_read_chromium_db_version(conn), 24)

    def test_web_login_cookie_header_and_browser_order(self):
        hdr = format_cookie_header(
            [
                ("session_id", "abc"),
                ("empty", ""),
                ("session_id", "xyz"),
                ("locale", "en"),
            ]
        )
        self.assertEqual(hdr, "session_id=xyz; locale=en")

        auto_order = _browser_order("auto")
        for br in (
            "brave",
            "firefox",
            "chrome",
            "chromium",
            "vivaldi",
            "opera",
            "edge",
        ):
            self.assertIn(br, auto_order)
            self.assertIsInstance(_chromium_cookie_files(br), list)

        if os.environ.get("DISPLAY"):
            from unittest.mock import MagicMock
            from xattendo_widget.ui.web_login_window import WebLoginWindow

            cfg_svc = MagicMock()
            cfg_svc.config = UserConfig()
            captured = []
            win = WebLoginWindow(
                config_service=cfg_svc,
                on_credentials_captured=lambda att, intra: captured.append(
                    (att, intra)
                ),
                on_open_external=lambda _url: None,
            )
            try:
                self.assertFalse(hasattr(win, "_maybe_schedule_auto_close"))
                self.assertFalse(hasattr(win, "_auto_close_id"))

                class _FakeCookie:
                    def __init__(self, name, value):
                        self._name = name
                        self._value = value

                    def get_name(self):
                        return self._name

                    def get_value(self):
                        return self._value

                    def get_expires(self):
                        return None

                cm = MagicMock()
                cm.get_cookies_finish.side_effect = [
                    [_FakeCookie("student_token", "tok_abc")],
                    [_FakeCookie("_intra_42_session_production", "sess_xyz")],
                ]
                win.show_all()
                with patch(
                    "xattendo_widget.ui.web_login_window.GLib.timeout_add"
                ) as mock_timeout:
                    win._on_attendo_cookies(
                        cm, object(), "https://attendo.1337.ma/profile"
                    )
                    win._on_intra_cookies_profile(
                        cm, object(), "https://profile.intra.42.fr/", []
                    )
                    mock_timeout.assert_not_called()
                self.assertTrue(win._got_attendo)
                self.assertTrue(win._got_intra)
                self.assertTrue(win.get_visible())

                # Window exit (×) button syncs and closes
                captured.clear()
                self.assertTrue(win._on_delete(win, None))
                self.assertFalse(win.get_visible())
                self.assertIn(("", ""), captured)

                # Sync & Close button syncs and closes
                win.show_all()
                captured.clear()
                win._on_done_clicked()
                self.assertFalse(win.get_visible())
                self.assertIn(("", ""), captured)
            finally:
                win.destroy()

    def test_embedded_web_cookies_and_browserless_sync(self):
        now = int(time.time())
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "web_cookies.sqlite"
            with sqlite3.connect(db_path) as conn:
                conn.execute(
                    "CREATE TABLE moz_cookies ("
                    "id INTEGER PRIMARY KEY, name TEXT, value TEXT, host TEXT, path TEXT, "
                    "expiry INTEGER, lastAccessed INTEGER, isSecure INTEGER, isHttpOnly INTEGER, sameSite INTEGER)"
                )
                conn.execute(
                    "INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        "student_token",
                        "expired_tok",
                        "attendo.1337.ma",
                        "/",
                        now - 60,
                        1,
                    ),
                )
                conn.execute(
                    "INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        "student_token",
                        "valid_tok_1",
                        "attendo.1337.ma",
                        "/",
                        now + 3600,
                        1,
                    ),
                )
                conn.execute(
                    "INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        "_intra_42_session_production",
                        "intra_sess_ok",
                        ".intra.42.fr",
                        "/",
                        now + 3600,
                        1,
                    ),
                )
                conn.execute(
                    "INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)",
                    ("cf_clearance", "cf_ok", ".42.fr", "/", now + 3600, 1),
                )
                conn.execute(
                    "INSERT INTO moz_cookies (name, value, host, path, expiry, isSecure) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        "_mkra_stck",
                        "stale_mkra",
                        "translate.intra.42.fr",
                        "/",
                        now - 10,
                        1,
                    ),
                )

            tokens = read_embedded_attendo_tokens(db_path)
            self.assertEqual(tokens, ["valid_tok_1"])

            jar = read_embedded_intra_cookie_jar(db_path)
            self.assertIsNotNone(jar)
            jar_names = {c.name for c in jar}
            self.assertEqual(
                jar_names, {"_intra_42_session_production", "cf_clearance"}
            )

            # End-to-end browserless AccountLinker.sync_sync (only web_cookies.sqlite, no external browsers, empty config tokens)
            today_iso = campus_today().isoformat()
            rsc_payload = json.dumps(
                [
                    1,
                    (
                        '{"login":"ael-biss","todayHoursEstimation":"02:00","todayHours":null,'
                        '"periods":['
                        f'{{"weekStart":"{today_iso}","weekEnd":"{today_iso}","total":4.0,'
                        f'"daily":[{{"date":"{today_iso}","hours":4.0,"counted":false}}]}}'
                        "]}"
                    ),
                ]
            )
            attendo_html = (
                "<html><body><p>Attendance target 30h per counted-day period</p>"
                f"<script>self.__next_f.push({rsc_payload})</script></body></html>"
            ).encode("utf-8")
            intra_json = json.dumps({today_iso: "02:30:00"}).encode("utf-8")

            class _FakeResp:
                def __init__(self, data: bytes) -> None:
                    self._data = data

                def read(self, _limit: int = -1) -> bytes:
                    return self._data

                def __enter__(self):
                    return self

                def __exit__(self, *_args):
                    return False

            class _FakeOpener:
                def open(self, req, timeout=10):
                    url = req.full_url
                    if "attendo.1337.ma" in url:
                        self.seen_attendo_cookie = req.get_header("Cookie")
                        return _FakeResp(attendo_html)
                    if "translate.intra.42.fr" in url:
                        return _FakeResp(intra_json)
                    raise AssertionError(f"Unexpected URL: {url}")

            with patch(
                "xattendo_widget.services.browser_cookies.EMBEDDED_WEB_COOKIE_DB",
                db_path,
            ), patch(
                "xattendo_widget.services.browser_cookies._firefox_profiles",
                return_value=[],
            ), patch(
                "xattendo_widget.services.browser_cookies._chromium_cookie_files",
                return_value=[],
            ), patch(
                "urllib.request.build_opener", return_value=_FakeOpener()
            ):
                state = AccountLinker().sync_sync(
                    browser_pref="auto",
                    intra_login="",
                    attendo_token="",
                    intra_cookie="",
                )
            self.assertTrue(state.attendo_linked)
            self.assertIsNone(state.attendo_error)
            self.assertTrue(state.intra_linked)
            self.assertIsNone(state.intra_error)
            self.assertEqual(state.login, "ael-biss")
            self.assertAlmostEqual(state.intra_today_seconds, 2.5 * 3600.0, places=1)

            # Also works with explicit attendo_token + intra_cookie and NO web_cookies.sqlite
            missing_db = Path(tmp) / "missing_web_cookies.sqlite"
            with patch(
                "xattendo_widget.services.browser_cookies.EMBEDDED_WEB_COOKIE_DB",
                missing_db,
            ), patch(
                "xattendo_widget.services.browser_cookies._firefox_profiles",
                return_value=[],
            ), patch(
                "xattendo_widget.services.browser_cookies._chromium_cookie_files",
                return_value=[],
            ), patch(
                "urllib.request.build_opener", return_value=_FakeOpener()
            ):
                state2 = AccountLinker().sync_sync(
                    browser_pref="auto",
                    intra_login="",
                    attendo_token="manual_tok",
                    intra_cookie="_intra_42_session_production=manual_sess",
                )
            self.assertTrue(state2.attendo_linked)
            self.assertTrue(state2.intra_linked)
            self.assertEqual(state2.login, "ael-biss")

            # Browser preference 'none' disables external browser readers and clear_embedded_web_cookies deletes db + wal/shm
            self.assertEqual(_browser_order("none"), ())
            self.assertEqual(read_attendo_tokens("none"), [])
            self.assertEqual(read_intra_cookie_jars("none"), [])
            self.assertEqual(
                UserConfig.from_dict({"browserPreference": "none"}).browser_preference,
                "none",
            )

            wal_path = db_path.with_name(f"{db_path.name}-wal")
            shm_path = db_path.with_name(f"{db_path.name}-shm")
            wal_path.write_text("wal", encoding="utf-8")
            shm_path.write_text("shm", encoding="utf-8")
            clear_embedded_web_cookies(db_path)
            self.assertFalse(db_path.exists())
            self.assertFalse(wal_path.exists())
            self.assertFalse(shm_path.exists())
