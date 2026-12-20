"""Unit tests for first-install calibration, dev-only JSONL logger, and idle detector fixes."""

import ctypes
import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from xattendo_widget.core.formatting import campus_zone
from xattendo_widget.models import LinkedAccountsState
from xattendo_widget.services.dev_logger import (
    DevEventLogger,
    is_bundled_pyz,
    is_dev_logging_allowed,
    redact_value,
)
from xattendo_widget.services.idle_monitor import IdleMonitor
from xattendo_widget.services.session_tracker import SessionTracker
from xattendo_widget.services.x11_topbar import (
    GENERIC_EVENT,
    XI_RAW_KEY_PRESS,
    XI_RAW_MOTION,
    XEvent,
    X11TopBarInputMonitor,
)


class _MotionFakeX11:
    def __init__(self, events):
        self._events = list(events)

    def XPending(self, _dpy):
        return len(self._events)

    def XNextEvent(self, _dpy, ev_ptr):
        evtype = self._events.pop(0)
        ev = ctypes.cast(ev_ptr, ctypes.POINTER(XEvent)).contents
        ev.type = GENERIC_EVENT
        ev.xcookie.extension = 131
        ev.xcookie.evtype = evtype


class TestCalibrationDevLogAndIdle(unittest.TestCase):
    def test_first_install_midday_calibration_flow_and_lock_cutoff(self):
        zone = campus_zone()
        base_dt = datetime.datetime(2026, 12, 20, 14, 0, 0, tzinfo=zone)
        t0 = base_dt.timestamp()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shared_db = tmp_path / "locks.sqlite3"
            with sqlite3.connect(shared_db) as db:
                db.execute(
                    "CREATE TABLE intervals (username TEXT, start REAL, end REAL, is_open INTEGER)"
                )
                # Pre-calibration morning lock (must NOT be subtracted after Attendo snapshot)
                db.execute(
                    "INSERT INTO intervals VALUES (?, ?, ?, 0)",
                    ("ael-biss", t0 - 7200.0, t0 - 5400.0),
                )

            tracker = SessionTracker(
                ledger_path=tmp_path / "sessions.json",
                lock_path=tmp_path / "sessions.lock",
                live_estimate_path=tmp_path / "missing_le.json",
                seat0_path=tmp_path / "missing_seat0.json",
                shared_history_db=shared_db,
                legacy_archive_db=tmp_path / "missing_legacy.sqlite3",
            )

            sess1 = {
                "host": "c1r1p1",
                "session_id": "c10",
                "username": "ael-biss",
                "uid": 1000,
                "start_ts": t0 - 3600.0,  # Session started 1h before widget install
                "state": "active",
            }
            with patch(
                "xattendo_widget.services.session_tracker.tracker.get_current_x11_session",
                return_value=sess1,
            ):
                snap1 = tracker.poll(now_ts=t0, onboarding_completed=False)
            self.assertTrue(snap1.calibration_pending)
            self.assertFalse(snap1.calibration_ready_to_snapshot)
            self.assertFalse(snap1.today_calibrated)

            # User logs out and logs back into a brand-new X11 session c11
            t_relogin = t0 + 120.0
            sess2 = {
                "host": "c1r1p1",
                "session_id": "c11",
                "username": "ael-biss",
                "uid": 1000,
                "start_ts": t_relogin,
                "state": "active",
            }
            with patch(
                "xattendo_widget.services.session_tracker.tracker.get_current_x11_session",
                return_value=sess2,
            ):
                snap2 = tracker.poll(now_ts=t_relogin + 10.0)
                self.assertTrue(snap2.calibration_pending)
                self.assertTrue(snap2.calibration_ready_to_snapshot)

                # Attendo sync completes at t_relogin + 60s:
                # todayHoursEstimation (5h 30m) is GROSS including old locks;
                # todayHours (2h 04m) is official NET from closed sessions -> MUST snapshot todayHours!
                t_snap = t_relogin + 60.0
                linked = LinkedAccountsState(
                    attendo_linked=True,
                    intra_linked=True,
                    attendo_live_seconds=5 * 3600.0 + 30 * 60.0,
                    attendo_recorded_today_seconds=2 * 3600.0 + 4 * 60.0,
                    intra_today_seconds=6 * 3600.0,
                    fetched_at=t_snap,
                )
                changed = tracker.reconcile_calibration_with_sync(
                    linked, now_ts=t_snap
                )
                self.assertTrue(changed)

                # 600s after relogin, with a 120s lock interval inside session c11
                t_later = t_relogin + 600.0
                seat0 = tmp_path / "seat0.json"
                seat0.write_text(
                    json.dumps(
                        {
                            "username": "ael-biss",
                            "uid": 1000,
                            "session": "c11",
                            "locked": False,
                            "intervals": [[t_relogin + 100.0, t_relogin + 220.0]],
                        }
                    ),
                    encoding="utf-8",
                )
                tracker.seat0_path = seat0
                snap3 = tracker.poll(now_ts=t_later)

            self.assertFalse(snap3.calibration_pending)
            self.assertTrue(snap3.today_calibrated)
            expected_net = (2 * 3600.0 + 4 * 60.0) + (600.0 - 120.0)
            self.assertAlmostEqual(snap3.today.net_seconds, expected_net, places=1)
            self.assertAlmostEqual(snap3.today.locked_seconds, 120.0, places=1)

    def test_fresh_zero_day_skips_calibration_and_manual_recalibration_works(self):
        zone = campus_zone()
        t0 = datetime.datetime(2026, 12, 20, 9, 0, 0, tzinfo=zone).timestamp()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            tracker = SessionTracker(
                ledger_path=tmp_path / "sessions.json",
                lock_path=tmp_path / "sessions.lock",
                live_estimate_path=tmp_path / "missing_le.json",
                seat0_path=tmp_path / "missing_seat0.json",
                shared_history_db=tmp_path / "missing.sqlite3",
                legacy_archive_db=tmp_path / "missing_legacy.sqlite3",
            )
            sess = {
                "host": "c1r1p1",
                "session_id": "c1",
                "username": "ael-biss",
                "uid": 1000,
                "start_ts": t0 - 20.0,  # Brand-new session (< 3 min old)
                "state": "active",
            }
            with patch(
                "xattendo_widget.services.session_tracker.tracker.get_current_x11_session",
                return_value=sess,
            ):
                snap = tracker.poll(now_ts=t0, onboarding_completed=False)
                self.assertFalse(snap.calibration_pending)
                linked_zero = LinkedAccountsState(
                    attendo_linked=True,
                    attendo_live_seconds=0.0,
                    intra_linked=True,
                    intra_today_seconds=20.0,
                    fetched_at=t0,
                )
                self.assertTrue(
                    tracker.reconcile_calibration_with_sync(linked_zero, now_ts=t0)
                )
                snap_after = tracker.poll(now_ts=t0 + 5.0)
                self.assertFalse(snap_after.calibration_pending)

                # Manual recalibration from Settings enters pending & can dismiss banner
                tracker.request_manual_calibration(now_ts=t0 + 10.0)
                snap_manual = tracker.poll(now_ts=t0 + 12.0)
                self.assertTrue(snap_manual.calibration_pending)
                self.assertFalse(snap_manual.calibration_dismissed)
                self.assertTrue(tracker.dismiss_calibration_banner())
                snap_dismissed = tracker.poll(now_ts=t0 + 14.0)
                self.assertTrue(snap_dismissed.calibration_pending)
                self.assertTrue(snap_dismissed.calibration_dismissed)

    def test_dev_logger_jsonl_redaction_rotation_pruning_and_pyz_gate(self):
        redacted = redact_value(
            {
                "attendo_token": "secret123",
                "nested": {"intraCookie": "abc", "safe": 42},
            }
        )
        self.assertEqual(redacted["attendo_token"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["intraCookie"], "[REDACTED]")
        self.assertEqual(redacted["nested"]["safe"], 42)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            log_dir = tmp_path / ".dev_logs"
            log_dir.mkdir()
            old_file = log_dir / "events-2026-12-01.jsonl"
            old_file.write_text('{"old":true}\n', encoding="utf-8")

            logger = DevEventLogger(
                enabled=True, log_dir=log_dir, max_bytes=1024, retention_days=7
            )
            now_dt = datetime.datetime(
                2026, 12, 20, 12, 0, 0, tzinfo=datetime.timezone.utc
            )
            # First write prunes stale file and writes valid JSONL
            for i in range(15):
                ok = logger.log(
                    "idle",
                    "heartbeat",
                    {"idx": i, "attendo_token": "tok_hidden", "pad": "x" * 100},
                    now_dt=now_dt,
                )
                self.assertTrue(ok)
            self.assertFalse(old_file.exists())

            files = sorted(log_dir.glob("events-2026-12-20*.jsonl"))
            self.assertGreaterEqual(len(files), 2)  # Rotated past 1024 bytes
            first_line = files[0].read_text(encoding="utf-8").splitlines()[0]
            parsed = json.loads(first_line)
            self.assertEqual(parsed["cat"], "idle")
            self.assertEqual(parsed["data"]["attendo_token"], "[REDACTED]")

            # Bundled .pyz path is strictly disallowed from dev logging
            pyz = tmp_path / "xattendo-widget.pyz"
            with zipfile.ZipFile(pyz, "w") as zf:
                zf.writestr("__main__.py", "pass\n")
            self.assertTrue(is_bundled_pyz(str(pyz)))
            self.assertFalse(
                is_dev_logging_allowed(cli_flag=True, repo_dir=str(pyz), allow_in_tests=True)
            )

    def test_idle_monitor_raw_input_ignores_xresetscreensaver_and_filters_jitter(self):
        monitor = IdleMonitor()
        with patch.object(
            monitor, "_query_xss_idle_seconds", return_value=2.0
        ), patch.object(monitor, "_query_mutter_idle_seconds", return_value=2.0):
            monitor.set_raw_input_active(True, mono_ts=100.0)
            monitor.record_activity(mono_ts=100.0)
            # Even though browser/video called XResetScreenSaver (xss_idle=2.0s),
            # real hardware inactivity is 275s -> must NOT be masked to 2.0s!
            diag = monitor.get_idle_diagnostics(now_mono=375.0)
            self.assertEqual(diag["source"], "xinput2_raw")
            self.assertAlmostEqual(diag["effective"], 275.0, places=2)
            self.assertAlmostEqual(diag["xss_idle"], 2.0, places=2)

        # Jitter filter: 0px or 2px raw motion must NOT fire on_activity; >=4px does
        activity_hits = []
        top_mon = X11TopBarInputMonitor(
            on_button_press=lambda *_a: None,
            on_button_release=lambda *_a: None,
            on_motion=lambda *_a: None,
            on_activity=lambda: activity_hits.append("hit"),
            activity_only=True,
        )
        top_mon._dpy = 1
        top_mon._xi_opcode = 131
        top_mon._last_activity_pointer = (500, 500)

        for ptr, evs in (
            ((500, 500, 0), [XI_RAW_MOTION]),  # 0px -> ignored
            ((501, 501, 0), [XI_RAW_MOTION]),  # 2px Manhattan -> ignored
            ((505, 500, 0), [XI_RAW_MOTION]),  # 5px -> real activity
            ((505, 500, 0), [XI_RAW_KEY_PRESS]),  # key -> always activity
        ):
            top_mon._libx11 = _MotionFakeX11(evs)
            with patch.object(top_mon, "query_pointer", return_value=ptr):
                top_mon._on_x11_io(None, 0)
        self.assertEqual(len(activity_hits), 2)

        # Stuck screensaver_active reconciles cleanly when unlocked user activity arrives
        top_mon._screensaver_active = True
        self.assertFalse(
            top_mon.reconcile_screensaver_active(force_clear_if_unlocked=True)
        )
        self.assertFalse(top_mon.screensaver_active)
