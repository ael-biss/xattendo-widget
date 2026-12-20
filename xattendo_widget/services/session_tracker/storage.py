"""JSON ledger and legacy SQLite lock-history persistence."""

import fcntl
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

from xattendo_widget.constants import LEGACY_ARCHIVE_DB, SHARED_HISTORY_DB
from xattendo_widget.services.session_tracker.math import compute_session_stats

_T = TypeVar("_T")


def _update_ledger_locked(
    ledger_path: Path,
    lock_path: Path,
    mutator: Callable[[Dict[str, Any]], Tuple[bool, _T]],
) -> _T:
    """Acquire exclusive file lock, read ledger, run mutator(ledger) -> (save, result), and save atomically."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh, fcntl.LOCK_EX)
        try:
            ledger = _read_ledger_file(ledger_path)
            should_save, result = mutator(ledger)
            if should_save:
                _save_ledger_atomic(ledger_path, ledger)
            return result
        finally:
            fcntl.flock(lock_fh, fcntl.LOCK_UN)


def _read_ledger_file(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {"version": 1, "sessions": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sessions"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"version": 1, "sessions": {}}


def _save_ledger_atomic(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def _merge_live_estimate_readonly(
    ledger: Dict[str, Any],
    le_data: Dict[str, Any],
    current_key: Optional[str],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Return read-only merged (sessions, baselines) combining ledger with live_estimate."""
    merged_sessions = dict(ledger.get("sessions", {}))
    baselines = dict(ledger.get("baselines", {}))
    for k, v in le_data.get("sessions", {}).items():
        if k not in merged_sessions:
            merged_sessions[k] = v
        elif k != current_key and float(v.get("last_seen", 0.0)) > float(
            merged_sessions[k].get("last_seen", 0.0)
        ):
            merged_sessions[k] = v
    for k, v in le_data.get("baselines", {}).items():
        baselines.setdefault(k, v)
    return (merged_sessions, baselines)


def _finalize_session(rec: Dict[str, Any], end_ts: float) -> None:
    rec["closed"] = True
    rec["last_seen"] = max(float(rec.get("last_seen", end_ts)), end_ts)
    rec["end_ts"] = rec["last_seen"]
    for iv in rec.get("intervals", []):
        if iv[1] is None:
            iv[1] = rec["end_ts"]
    rec["locked"] = False


def _read_sqlite_day_locks(
    username: str,
    day_start: float,
    day_end: float,
    shared_db: Path,
    legacy_db: Path,
) -> List[List[Optional[float]]]:
    """Read-only query of shared/legacy SQLite lock archives for [day_start, day_end]."""
    rows: List[List[Optional[float]]] = []
    if shared_db.is_file():
        try:
            with sqlite3.connect(
                shared_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=1
            ) as db:
                for a, b in db.execute(
                    "SELECT start, end FROM intervals WHERE username = ? AND end > ? AND start < ? ORDER BY start",
                    (username, day_start, day_end),
                ).fetchall():
                    rows.append([float(a), float(b)])
        except (OSError, sqlite3.Error):
            pass
    if legacy_db.is_file():
        try:
            with sqlite3.connect(
                legacy_db.resolve().as_uri() + "?mode=ro", uri=True, timeout=1
            ) as db:
                for a, b in db.execute(
                    "SELECT start, end FROM locks WHERE username = ?",
                    (username,),
                ).fetchall():
                    rows.append([float(a), float(b)])
        except (OSError, sqlite3.Error):
            pass
    return rows
