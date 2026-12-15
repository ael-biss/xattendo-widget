"""Standalone local X11 session & ft_lock tracker (modeled on live-estimate)."""

from xattendo_widget.services.session_tracker.math import (
    compute_session_stats,
    compute_window_totals,
    merge_session_intervals,
    normalize_and_sum_locks,
)
from xattendo_widget.services.session_tracker.probes import (
    get_current_x11_session,
    parse_loginctl_timestamp,
    read_seat0_lock_state,
)
from xattendo_widget.services.session_tracker.storage import (
    _finalize_session,
    _read_ledger_file,
    _read_sqlite_day_locks,
    _save_ledger_atomic,
)
from xattendo_widget.services.session_tracker.tracker import (
    STALE_SESSION_TIMEOUT_SEC,
    SessionTracker,
)

__all__ = [
    "STALE_SESSION_TIMEOUT_SEC",
    "SessionTracker",
    "parse_loginctl_timestamp",
    "get_current_x11_session",
    "read_seat0_lock_state",
    "merge_session_intervals",
    "normalize_and_sum_locks",
    "compute_window_totals",
    "compute_session_stats",
]
