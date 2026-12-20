"""First-install and manual logout/login Attendo baseline calibration helpers."""

import datetime
from typing import Any, Dict, List, Optional, Tuple

from xattendo_widget.core.formatting import campus_zone
from xattendo_widget.models import LinkedAccountsState

FIRST_INSTALL_SESSION_AGE_SEC = 180.0
PRIOR_TIME_THRESHOLD_SEC = 60.0


def ensure_calibration_state(
    ledger: Dict[str, Any],
    current: Optional[Dict[str, Any]],
    current_key: Optional[str],
    now_ts: float,
    today_iso: str,
    *,
    had_prior_sessions: bool,
    onboarding_completed: bool = False,
) -> Tuple[Dict[str, Any], Optional[str]]:
    """Initialize or advance ledger['calibration']; returns (cal_dict, event_name_or_none)."""
    cal = ledger.get("calibration")
    if isinstance(cal, dict) and cal.get("status") in (
        "calibrated",
        "pending",
        "checking",
    ):
        if (
            cal.get("status") in ("pending", "checking")
            and cal.get("pending_date")
            and cal.get("pending_date") != today_iso
        ):
            cal = {
                "status": "calibrated",
                "reason": "new_day",
                "calibrated_at": now_ts,
                "calibrated_date": today_iso,
            }
            ledger["calibration"] = cal
            return (cal, "calibration_cleared_new_day")
        return (cal, None)

    if had_prior_sessions or onboarding_completed:
        cal = {
            "status": "calibrated",
            "reason": "existing_install",
            "calibrated_at": now_ts,
            "calibrated_date": today_iso,
        }
        ledger["calibration"] = cal
        return (cal, "calibration_existing_install")

    session_age = (
        max(0.0, now_ts - float(current["start_ts"]))
        if (current is not None and current.get("start_ts") is not None)
        else 0.0
    )
    if current_key is not None and session_age > FIRST_INSTALL_SESSION_AGE_SEC:
        cal = {
            "status": "pending",
            "reason": "first_install",
            "pending_since_session_key": current_key,
            "pending_date": today_iso,
            "created_at": now_ts,
            "dismissed": False,
        }
        ledger["calibration"] = cal
        return (cal, "calibration_pending_midday")

    cal = {
        "status": "checking",
        "reason": "first_install",
        "pending_since_session_key": current_key,
        "pending_date": today_iso,
        "created_at": now_ts,
        "dismissed": False,
    }
    ledger["calibration"] = cal
    return (cal, "calibration_checking_fresh")


def is_ready_to_snapshot(
    cal: Optional[Dict[str, Any]],
    current_key: Optional[str],
    today_iso: str,
) -> bool:
    """Return True when calibration is pending and a NEW X11 session has started today."""
    if not isinstance(cal, dict) or cal.get("status") != "pending":
        return False
    if cal.get("pending_date") != today_iso:
        return False
    if not current_key:
        return False
    prev_key = cal.get("pending_since_session_key")
    return bool(prev_key) and current_key != prev_key


def apply_sync_to_calibration(
    ledger: Dict[str, Any],
    linked: Optional[LinkedAccountsState],
    current_key: Optional[str],
    now_ts: float,
    today_iso: str,
    current_session_start_ts: Optional[float] = None,
) -> Tuple[bool, Optional[str], Dict[str, Any]]:
    """Advance checking/pending calibration using freshly synced Attendo/Intra data."""
    cal = ledger.get("calibration")
    if not isinstance(cal, dict) or linked is None:
        return (False, None, {})

    status = cal.get("status")
    if status == "checking":
        if not (linked.attendo_linked or linked.intra_linked):
            return (False, None, {})
        prior_sec = 0.0
        for val in (
            linked.attendo_recorded_today_seconds,
            linked.attendo_live_seconds,
            linked.intra_today_seconds,
        ):
            if val is not None:
                prior_sec = max(prior_sec, float(val))
        if prior_sec >= PRIOR_TIME_THRESHOLD_SEC and current_key:
            ledger["calibration"] = {
                "status": "pending",
                "reason": "first_install",
                "pending_since_session_key": current_key,
                "pending_date": today_iso,
                "created_at": now_ts,
                "dismissed": False,
            }
            return (
                True,
                "calibration_promoted_midday",
                {"prior_sec": round(prior_sec, 1), "session_key": current_key},
            )
        ledger["calibration"] = {
            "status": "calibrated",
            "reason": "fresh_day_zero",
            "calibrated_at": now_ts,
            "calibrated_date": today_iso,
        }
        return (
            True,
            "calibration_skipped_fresh",
            {"prior_sec": round(prior_sec, 1)},
        )

    if status == "pending" and is_ready_to_snapshot(cal, current_key, today_iso):
        if not linked.attendo_linked:
            return (False, None, {})
        # Attendo's `todayHours` (`attendo_recorded_today_seconds`) is official NET
        # time from closed sessions (excluding locked intervals), whereas
        # `todayHoursEstimation` (`attendo_live_seconds`) includes locked time.
        if linked.attendo_recorded_today_seconds is not None:
            attendo_sec = max(0.0, float(linked.attendo_recorded_today_seconds))
            source = "attendo_recorded"
        else:
            attendo_sec = 0.0
            source = "attendo_zero"

        cutoff_ts = (
            float(current_session_start_ts)
            if (current_session_start_ts is not None and current_session_start_ts <= now_ts)
            else now_ts
        )
        baselines = ledger.setdefault("baselines", {})
        baselines[today_iso] = {
            "ts": now_ts,
            "cutoff_ts": cutoff_ts,
            "net_sec": attendo_sec,
            "date": today_iso,
            "source": source,
            "session_key": current_key,
        }
        ledger["calibration"] = {
            "status": "calibrated",
            "reason": cal.get("reason", "first_install"),
            "calibrated_at": now_ts,
            "calibrated_date": today_iso,
            "baseline_net_sec": attendo_sec,
            "cutoff_ts": cutoff_ts,
            "source": source,
        }
        return (
            True,
            "calibration_completed",
            {
                "date": today_iso,
                "baseline_net_sec": round(attendo_sec, 1),
                "cutoff_ts": round(cutoff_ts, 3),
                "source": source,
                "session_key": current_key,
            },
        )

    return (False, None, {})


def start_manual_calibration(
    ledger: Dict[str, Any],
    current_key: Optional[str],
    now_ts: float,
    today_iso: str,
) -> Dict[str, Any]:
    """Mark calibration pending after user requests manual re-calibration from Settings."""
    cal = {
        "status": "pending",
        "reason": "manual",
        "pending_since_session_key": current_key,
        "pending_date": today_iso,
        "created_at": now_ts,
        "dismissed": False,
    }
    ledger["calibration"] = cal
    return cal


def dismiss_calibration_banner(ledger: Dict[str, Any]) -> bool:
    """Hide the popup banner while keeping pending calibration active for next login."""
    cal = ledger.get("calibration")
    if isinstance(cal, dict) and cal.get("status") == "pending":
        cal["dismissed"] = True
        return True
    return False


def get_day_baseline_info(
    baselines: Optional[Dict[str, Any]],
    day_iso: str,
) -> Tuple[bool, float, Optional[float]]:
    """Return (has_calibrated_baseline, baseline_net_sec, cutoff_ts) for day_iso."""
    if not baselines:
        return (False, 0.0, None)
    entry = baselines.get(day_iso)
    if not isinstance(entry, dict):
        return (False, 0.0, None)
    cutoff = entry.get("cutoff_ts")
    if cutoff is None:
        return (False, 0.0, None)
    try:
        return (True, max(0.0, float(entry.get("net_sec", 0.0))), float(cutoff))
    except (TypeError, ValueError):
        return (False, 0.0, None)


def extract_baseline_excluded_ranges(
    baselines: Optional[Dict[str, Any]],
    win_start: float,
    win_end: float,
) -> List[Tuple[float, float]]:
    """Return sorted [day_start, cutoff_ts] ranges covered by calibrated daily baselines."""
    if not baselines:
        return []
    zone = campus_zone()
    ranges: List[Tuple[float, float]] = []
    for key, entry in baselines.items():
        if not isinstance(entry, dict):
            continue
        cutoff_raw = entry.get("cutoff_ts")
        if cutoff_raw is None:
            continue
        try:
            cutoff_ts = float(cutoff_raw)
        except (TypeError, ValueError):
            continue
        date_str = str(entry.get("date") or key or "")[:10]
        try:
            d_obj = datetime.date.fromisoformat(date_str)
            day_start = datetime.datetime.combine(d_obj, datetime.time(), zone).timestamp()
        except ValueError:
            dt = datetime.datetime.fromtimestamp(cutoff_ts, zone)
            day_start = dt.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        lo = max(day_start, win_start)
        hi = min(cutoff_ts, win_end)
        if hi > lo:
            ranges.append((lo, hi))
    ranges.sort()
    return ranges
