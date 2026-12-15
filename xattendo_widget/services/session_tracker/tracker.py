"""SessionTracker polling loop and LocalTrackerSnapshot builder."""

import datetime
import fcntl
import getpass
import os
from pathlib import Path
import socket
import time
from typing import Any, Dict, List, Optional, Tuple

from xattendo_widget.constants import (
    LEGACY_ARCHIVE_DB,
    LIVE_ESTIMATE_LEDGER_FILE,
    LOCK_STATE_FILE,
    SESSIONS_LEDGER_FILE,
    SESSIONS_LOCK_FILE,
    SHARED_HISTORY_DB,
)
from xattendo_widget.core.calculator import (
    attendo_period_bounds,
    campus_now,
    campus_zone,
)
from xattendo_widget.models import (
    LocalTrackerSnapshot,
    LockPeriod,
    SessionRecord,
    WindowTotals,
)
from xattendo_widget.services.session_tracker.math import (
    compute_session_stats,
    compute_window_totals,
    merge_session_intervals,
    normalize_and_sum_locks,
)
from xattendo_widget.services.session_tracker.probes import (
    get_current_x11_session,
    read_seat0_lock_state,
)
from xattendo_widget.services.session_tracker.storage import (
    _finalize_session,
    _read_ledger_file,
    _read_sqlite_day_locks,
    _save_ledger_atomic,
)

STALE_SESSION_TIMEOUT_SEC = 90.0


class SessionTracker:
    """Tracks active local X11 session + ft_lock intervals and merges read-only live-estimate history."""

    def __init__(
        self,
        ledger_path: Path = Path(SESSIONS_LEDGER_FILE),
        lock_path: Path = Path(SESSIONS_LOCK_FILE),
        live_estimate_path: Path = Path(LIVE_ESTIMATE_LEDGER_FILE),
        seat0_path: Path = Path(LOCK_STATE_FILE),
        shared_history_db: Path = Path(SHARED_HISTORY_DB),
        legacy_archive_db: Path = Path(LEGACY_ARCHIVE_DB),
    ) -> None:
        self.ledger_path = ledger_path
        self.lock_path = lock_path
        self.live_estimate_path = live_estimate_path
        self.seat0_path = seat0_path
        self.shared_history_db = shared_history_db
        self.legacy_archive_db = legacy_archive_db

    def poll(
        self,
        closing: bool = False,
        now_ts: Optional[float] = None,
        period_bounds: Optional[Tuple[datetime.date, datetime.date]] = None,
    ) -> LocalTrackerSnapshot:
        ts = now_ts if now_ts is not None else time.time()
        current = get_current_x11_session()
        current_key: Optional[str] = None

        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.lock_path, "w", encoding="utf-8") as lock_fh:
            fcntl.flock(lock_fh, fcntl.LOCK_EX)
            try:
                ledger = _read_ledger_file(self.ledger_path)
                sessions: Dict[str, Any] = ledger["sessions"]

                if current is not None:
                    current_key = f"{current['host']}|{current['session_id']}|{int(current['start_ts'])}"

                for key, rec in list(sessions.items()):
                    if key == current_key or rec.get("closed"):
                        continue
                    same_host = (
                        current is not None and rec.get("host") == current["host"]
                    )
                    stale = (
                        ts - float(rec.get("last_seen", ts))
                    ) > STALE_SESSION_TIMEOUT_SEC
                    if same_host or stale:
                        _finalize_session(rec, float(rec.get("last_seen", ts)))

                if current is not None and current_key is not None:
                    rec = sessions.setdefault(
                        current_key,
                        {
                            "host": current["host"],
                            "session_id": current["session_id"],
                            "username": current["username"],
                            "uid": current["uid"],
                            "start_ts": current["start_ts"],
                            "last_seen": ts,
                            "end_ts": None,
                            "closed": False,
                            "locked": False,
                            "intervals": [],
                        },
                    )
                    is_locked, raw_intervals = read_seat0_lock_state(
                        current["username"],
                        current["uid"],
                        current["session_id"],
                        state_path=self.seat0_path,
                    )
                    rec["intervals"] = merge_session_intervals(
                        rec.get("intervals", []),
                        raw_intervals,
                        float(rec["start_ts"]),
                        ts,
                    )
                    if not is_locked:
                        for iv in rec["intervals"]:
                            if iv[1] is None:
                                iv[1] = ts
                    rec["locked"] = is_locked
                    rec["last_seen"] = ts
                    if closing or current["state"] == "closing":
                        _finalize_session(rec, ts)

                _save_ledger_atomic(self.ledger_path, ledger)
            finally:
                fcntl.flock(lock_fh, fcntl.LOCK_UN)

        # Read-only merge with live_estimate/sessions.json if present (never mutates live_estimate)
        merged_sessions = dict(ledger.get("sessions", {}))
        baselines = dict(ledger.get("baselines", {}))
        le_data = _read_ledger_file(self.live_estimate_path)
        for k, v in le_data.get("sessions", {}).items():
            if k not in merged_sessions:
                merged_sessions[k] = v
            elif k != current_key and float(v.get("last_seen", 0.0)) > float(
                merged_sessions[k].get("last_seen", 0.0)
            ):
                merged_sessions[k] = v
        for k, v in le_data.get("baselines", {}).items():
            baselines.setdefault(k, v)

        username = (
            (current.get("username") if current else None)
            or os.environ.get("USER")
            or getpass.getuser()
        )
        return self._build_snapshot(
            merged_sessions,
            baselines,
            current_key,
            ts,
            username=username,
            shared_db=self.shared_history_db,
            legacy_db=self.legacy_archive_db,
            period_bounds=period_bounds,
        )

    @staticmethod
    def _build_snapshot(
        sessions: Dict[str, Any],
        baselines: Dict[str, Any],
        current_key: Optional[str],
        now_ts: float,
        username: Optional[str] = None,
        shared_db: Path = Path(SHARED_HISTORY_DB),
        legacy_db: Path = Path(LEGACY_ARCHIVE_DB),
        period_bounds: Optional[Tuple[datetime.date, datetime.date]] = None,
    ) -> LocalTrackerSnapshot:
        zone = campus_zone()
        now_dt = campus_now(datetime.datetime.fromtimestamp(now_ts, zone))
        day_start = now_dt.replace(
            hour=0, minute=0, second=0, microsecond=0
        ).timestamp()
        p_start_d, p_end_d = (
            period_bounds
            if period_bounds is not None
            else attendo_period_bounds(now_dt)
        )
        period_start = datetime.datetime.combine(
            p_start_d, datetime.time(), zone
        ).timestamp()
        week_start = (
            (now_dt - datetime.timedelta(days=now_dt.weekday()))
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .timestamp()
        )
        month_start = now_dt.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        ).timestamp()

        cur_stats = (
            compute_session_stats(sessions[current_key], True, now_ts)
            if (current_key and current_key in sessions)
            else None
        )

        today_tot = compute_window_totals(
            sessions, current_key, day_start, now_ts, now_ts, baselines
        )
        period_tot = compute_window_totals(
            sessions, current_key, period_start, now_ts, now_ts, baselines
        )
        week_tot = compute_window_totals(
            sessions, current_key, week_start, now_ts, now_ts, baselines
        )
        month_tot = compute_window_totals(
            sessions, current_key, month_start, now_ts, now_ts, baselines
        )

        # Collect today's lock intervals across sessions + read-only SQLite archives
        today_iv: List[List[Optional[float]]] = []
        for key, rec in sessions.items():
            s_end = (
                now_ts
                if (key == current_key and not rec.get("closed"))
                else float(rec.get("end_ts") or rec.get("last_seen") or now_ts)
            )
            for iv_s, iv_e in rec.get("intervals", []):
                today_iv.append(
                    [
                        iv_s,
                        (
                            iv_e
                            if iv_e is not None
                            else (None if key == current_key else s_end)
                        ),
                    ]
                )
        user = username or os.environ.get("USER") or getpass.getuser()
        today_iv.extend(
            _read_sqlite_day_locks(user, day_start, now_ts, shared_db, legacy_db)
        )
        total_locked_today, _, merged_locks = normalize_and_sum_locks(
            today_iv, day_start, now_ts, now_ts
        )
        today_tot = WindowTotals(
            net_seconds=max(0.0, today_tot.gross_seconds - total_locked_today),
            locked_seconds=max(today_tot.locked_seconds, total_locked_today),
            gross_seconds=today_tot.gross_seconds,
            sessions=today_tot.sessions,
        )
        today_locks = [
            LockPeriod(
                start=datetime.datetime.fromtimestamp(a, zone).isoformat(),
                end=datetime.datetime.fromtimestamp(b, zone).isoformat(),
                seconds=max(0.0, b - a),
                ongoing=is_open,
            )
            for a, b, is_open in merged_locks
        ]

        ordered = sorted(
            sessions.items(), key=lambda kv: float(kv[1]["start_ts"]), reverse=True
        )
        recent = [
            compute_session_stats(rec, key == current_key, now_ts)
            for key, rec in ordered[:20]
        ]

        return LocalTrackerSnapshot(
            now_ts=now_ts,
            current_session=cur_stats,
            today=today_tot,
            period_start=p_start_d.isoformat(),
            period_end=p_end_d.isoformat(),
            period=period_tot,
            week=week_tot,
            month=month_tot,
            today_locks=today_locks,
            recent_sessions=recent,
        )
