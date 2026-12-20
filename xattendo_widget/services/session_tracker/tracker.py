"""SessionTracker polling loop and LocalTrackerSnapshot builder."""

import datetime
import getpass
import os
from pathlib import Path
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
    LinkedAccountsState,
    LocalTrackerSnapshot,
    LockPeriod,
    SessionRecord,
    WindowTotals,
)
from xattendo_widget.services.dev_logger import log_dev_event
from xattendo_widget.services.session_tracker.calibration import (
    apply_sync_to_calibration,
    dismiss_calibration_banner,
    ensure_calibration_state,
    get_day_baseline_info,
    is_ready_to_snapshot,
    start_manual_calibration,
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
    _merge_live_estimate_readonly,
    _read_ledger_file,
    _read_sqlite_day_locks,
    _update_ledger_locked,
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
        self._last_logged_session_key: Optional[str] = None
        self._last_logged_locked: Optional[bool] = None

    def poll(
        self,
        closing: bool = False,
        now_ts: Optional[float] = None,
        period_bounds: Optional[Tuple[datetime.date, datetime.date]] = None,
        onboarding_completed: bool = False,
    ) -> LocalTrackerSnapshot:
        ts = now_ts if now_ts is not None else time.time()
        today_iso = campus_now(datetime.datetime.fromtimestamp(ts, campus_zone())).date().isoformat()
        current = get_current_x11_session()
        current_key = self._current_session_key(current)
        le_data = _read_ledger_file(self.live_estimate_path)

        def _mutate_poll(ledger: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
            sessions: Dict[str, Any] = ledger["sessions"]
            had_prior_sessions = bool(sessions)

            for key, rec in list(sessions.items()):
                if key == current_key or rec.get("closed"):
                    continue
                same_host = current is not None and rec.get("host") == current["host"]
                stale = (ts - float(rec.get("last_seen", ts))) > STALE_SESSION_TIMEOUT_SEC
                if same_host or stale:
                    _finalize_session(rec, float(rec.get("last_seen", ts)))
                    log_dev_event(
                        "session",
                        "session_finalized",
                        {"key": key, "same_host": same_host, "stale": stale},
                    )

            if current is not None and current_key is not None:
                is_new = current_key not in sessions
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

                if is_new or self._last_logged_session_key != current_key:
                    self._last_logged_session_key = current_key
                    log_dev_event(
                        "session",
                        "session_active",
                        {
                            "key": current_key,
                            "is_new": is_new,
                            "locked": is_locked,
                            "intervals_count": len(rec["intervals"]),
                        },
                    )
                if self._last_logged_locked is not None and self._last_logged_locked != is_locked:
                    log_dev_event(
                        "lock",
                        "seat0_locked" if is_locked else "seat0_unlocked",
                        {"key": current_key, "intervals_count": len(rec["intervals"])},
                    )
                self._last_logged_locked = is_locked

            cal, cal_evt = ensure_calibration_state(
                ledger,
                current,
                current_key,
                ts,
                today_iso,
                had_prior_sessions=had_prior_sessions or bool(le_data.get("sessions")),
                onboarding_completed=onboarding_completed,
            )
            if cal_evt:
                log_dev_event("calibration", cal_evt, cal)
            return (True, ledger)

        ledger = _update_ledger_locked(self.ledger_path, self.lock_path, _mutate_poll)
        merged_sessions, baselines = _merge_live_estimate_readonly(
            ledger, le_data, current_key
        )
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
            calibration=ledger.get("calibration"),
        )

    @staticmethod
    def _current_session_key(current: Optional[Dict[str, Any]]) -> Optional[str]:
        if current is None:
            return None
        return f"{current['host']}|{current['session_id']}|{int(current['start_ts'])}"

    def reconcile_calibration_with_sync(
        self,
        linked: Optional[LinkedAccountsState],
        now_ts: Optional[float] = None,
    ) -> bool:
        """Advance pending/checking calibration using synced Attendo/Intra state."""
        ts = now_ts if now_ts is not None else time.time()
        today_iso = campus_now(datetime.datetime.fromtimestamp(ts, campus_zone())).date().isoformat()
        current = get_current_x11_session()
        current_key = self._current_session_key(current)
        cur_start = float(current["start_ts"]) if (current and current.get("start_ts") is not None) else None

        def _mutate(ledger: Dict[str, Any]) -> Tuple[bool, bool]:
            changed, evt, payload = apply_sync_to_calibration(
                ledger, linked, current_key, ts, today_iso, current_session_start_ts=cur_start
            )
            if changed and evt:
                log_dev_event("calibration", evt, payload)
            return (changed, changed)

        return _update_ledger_locked(self.ledger_path, self.lock_path, _mutate)

    def request_manual_calibration(self, now_ts: Optional[float] = None) -> Dict[str, Any]:
        """Put today's tracking into manual logout/login calibration mode."""
        ts = now_ts if now_ts is not None else time.time()
        today_iso = campus_now(datetime.datetime.fromtimestamp(ts, campus_zone())).date().isoformat()
        current_key = self._current_session_key(get_current_x11_session())

        def _mutate(ledger: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
            cal = start_manual_calibration(ledger, current_key, ts, today_iso)
            log_dev_event("calibration", "calibration_manual_requested", cal)
            return (True, cal)

        return _update_ledger_locked(self.ledger_path, self.lock_path, _mutate)

    def dismiss_calibration_banner(self) -> bool:
        """Hide the pending calibration banner without cancelling calibration on next login."""

        def _mutate(ledger: Dict[str, Any]) -> Tuple[bool, bool]:
            changed = dismiss_calibration_banner(ledger)
            if changed:
                log_dev_event("calibration", "calibration_banner_dismissed", {})
            return (changed, changed)

        return _update_ledger_locked(self.ledger_path, self.lock_path, _mutate)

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
        calibration: Optional[Dict[str, Any]] = None,
    ) -> LocalTrackerSnapshot:
        zone = campus_zone()
        now_dt = campus_now(datetime.datetime.fromtimestamp(now_ts, zone))
        today_iso = now_dt.date().isoformat()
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

        today_calibrated, today_base_sec, today_cutoff_ts = get_day_baseline_info(
            baselines, today_iso
        )
        lock_win_start = (
            max(day_start, today_cutoff_ts)
            if (today_calibrated and today_cutoff_ts is not None)
            else day_start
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
                eff_e = iv_e if iv_e is not None else (None if key == current_key else s_end)
                today_iv.append([iv_s, eff_e])
        user = username or os.environ.get("USER") or getpass.getuser()
        today_iv.extend(
            _read_sqlite_day_locks(user, lock_win_start, now_ts, shared_db, legacy_db)
        )
        total_locked_today, _, merged_locks = normalize_and_sum_locks(
            today_iv, lock_win_start, now_ts, now_ts
        )
        if today_calibrated:
            post_cutoff_gross = max(0.0, today_tot.gross_seconds - today_base_sec)
            eff_locked = min(post_cutoff_gross, max(today_tot.locked_seconds, total_locked_today))
            today_tot = WindowTotals(
                net_seconds=max(0.0, post_cutoff_gross - eff_locked) + today_base_sec,
                locked_seconds=eff_locked,
                gross_seconds=post_cutoff_gross + today_base_sec,
                sessions=today_tot.sessions,
            )
        else:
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

        cal_pending = bool(
            isinstance(calibration, dict)
            and calibration.get("status") == "pending"
            and calibration.get("pending_date") == today_iso
        )
        cal_ready = is_ready_to_snapshot(calibration, current_key, today_iso)
        cal_dismissed = bool(
            cal_pending and isinstance(calibration, dict) and calibration.get("dismissed")
        )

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
            calibration_pending=cal_pending,
            calibration_ready_to_snapshot=cal_ready,
            calibration_dismissed=cal_dismissed,
            today_calibrated=today_calibrated,
            today_baseline_seconds=today_base_sec,
        )
