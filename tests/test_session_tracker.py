"""Unit tests for session tracker locks, windows, ledger, and SQLite merging."""

import datetime
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest

from xattendo_widget.services.session_tracker import (
    SessionTracker,
    compute_session_stats,
    compute_window_totals,
    merge_session_intervals,
    normalize_and_sum_locks,
)


class TestSessionTracker(unittest.TestCase):
    def test_session_tracker_locks_and_windows(self):
        merged = merge_session_intervals(
            [[1000.0, 1200.0]],
            [[900.0, 950.0], [1000.5, 1300.0], [1500.0, None]],
            session_start=980.0,
            now_ts=1600.0,
        )
        self.assertEqual(merged, [[1000.0, 1300.0], [1500.0, None]])

        locked_sec, lock_cnt, _ = normalize_and_sum_locks(merged, 980.0, 1600.0, 1600.0)
        self.assertEqual(lock_cnt, 2)
        self.assertAlmostEqual(locked_sec, 400.0, places=2)

        sessions = {
            "host|c1|1000": {
                "host": "c3r3p4.1337.ma",
                "session_id": "c1",
                "start_ts": 1000.0,
                "end_ts": None,
                "last_seen": 2000.0,
                "closed": False,
                "locked": False,
                "intervals": [[1200.0, 1300.0], [1500.0, 1700.0]],
            }
        }
        st = compute_session_stats(sessions["host|c1|1000"], True, 2000.0)
        self.assertTrue(st.live)
        self.assertFalse(st.locked_now)
        self.assertAlmostEqual(st.gross_sec, 1000.0, places=2)
        self.assertAlmostEqual(st.locked_sec, 300.0, places=2)
        self.assertAlmostEqual(st.net_sec, 700.0, places=2)

        wt = compute_window_totals(sessions, "host|c1|1000", 0.0, 2000.0, 2000.0)
        self.assertEqual(wt.sessions, 1)
        self.assertAlmostEqual(wt.net_seconds, 700.0, places=2)

    def test_session_tracker_merges_live_estimate_readonly(self):
        now_ts = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            le_path = tmp_path / "le_sessions.json"
            le_payload = {
                "version": 1,
                "sessions": {
                    "c3r3p4|c21|100": {
                        "host": "c3r3p4.1337.ma",
                        "session_id": "c21",
                        "start_ts": now_ts - 3600.0,
                        "end_ts": now_ts - 1800.0,
                        "last_seen": now_ts - 1800.0,
                        "closed": True,
                        "locked": False,
                        "intervals": [[now_ts - 3000.0, now_ts - 2400.0]],
                    }
                },
            }
            le_path.write_text(json.dumps(le_payload), encoding="utf-8")
            tracker = SessionTracker(
                ledger_path=tmp_path / "x_sessions.json",
                lock_path=tmp_path / "x_sessions.lock",
                live_estimate_path=le_path,
                seat0_path=tmp_path / "missing_seat0.json",
            )
            snap = tracker.poll(now_ts=now_ts)
            self.assertGreaterEqual(snap.period.net_seconds, 1200.0)
            self.assertTrue(
                any(s.session_id == "c21" and not s.live for s in snap.recent_sessions)
            )
            # live_estimate ledger untouched
            self.assertEqual(
                json.loads(le_path.read_text(encoding="utf-8")), le_payload
            )

    def test_session_tracker_merges_sqlite_day_locks_without_double_count(self):
        now_ts = (
            datetime.datetime.now()
            .replace(hour=14, minute=0, second=0, microsecond=0)
            .timestamp()
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shared_db = tmp_path / "locks.sqlite3"
            with sqlite3.connect(shared_db) as db:
                db.execute(
                    "CREATE TABLE intervals (username TEXT, start REAL, end REAL, is_open INTEGER)"
                )
                # Morning lock: 600s, plus overlapping lock that should merge cleanly
                db.execute(
                    "INSERT INTO intervals VALUES (?, ?, ?, 0)",
                    ("ael-biss", now_ts - 1800, now_ts - 1200),
                )
                db.execute(
                    "INSERT INTO intervals VALUES (?, ?, ?, 0)",
                    ("ael-biss", now_ts - 1500, now_ts - 1100),
                )

            snap = SessionTracker._build_snapshot(
                sessions={},
                baselines={},
                current_key=None,
                now_ts=now_ts,
                username="ael-biss",
                shared_db=shared_db,
                legacy_db=tmp_path / "missing_legacy.sqlite3",
            )
            self.assertEqual(len(snap.today_locks), 1)
            self.assertAlmostEqual(snap.today.locked_seconds, 700.0, places=1)
