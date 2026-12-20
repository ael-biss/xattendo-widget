"""Session interval merging, lock normalization, and window total math."""

from typing import Any, Dict, List, Optional, Tuple

from xattendo_widget.models import LockPeriod, SessionRecord, WindowTotals
from xattendo_widget.services.session_tracker.calibration import (
    extract_baseline_excluded_ranges,
)


def _subtract_ranges(
    start_ts: float, end_ts: float, excluded: List[Tuple[float, float]]
) -> List[Tuple[float, float]]:
    """Return sub-intervals of [start_ts, end_ts] outside all sorted excluded ranges."""
    if end_ts <= start_ts:
        return []
    if not excluded:
        return [(start_ts, end_ts)]
    segs: List[Tuple[float, float]] = []
    cursor = start_ts
    for ex_s, ex_e in excluded:
        if ex_e <= cursor:
            continue
        if ex_s >= end_ts:
            break
        if ex_s > cursor:
            segs.append((cursor, min(ex_s, end_ts)))
        cursor = max(cursor, ex_e)
        if cursor >= end_ts:
            break
    if cursor < end_ts:
        segs.append((cursor, end_ts))
    return segs


def merge_session_intervals(
    existing: List[List[Optional[float]]],
    incoming: List[List[Optional[float]]],
    session_start: float,
    now_ts: float,
) -> List[List[Optional[float]]]:
    """Merge lock intervals belonging to this session without losing history."""
    merged: List[List[Optional[float]]] = [
        [float(iv[0]), (float(iv[1]) if iv[1] is not None else None)] for iv in existing
    ]

    for s, e in incoming:
        if e is not None and e <= session_start:
            continue
        clipped_s = max(float(s), session_start)
        clipped_e = min(float(e), now_ts) if e is not None else None
        if clipped_e is not None and clipped_e <= clipped_s:
            continue

        matched = False
        for idx, (es, ee) in enumerate(merged):
            if abs(es - clipped_s) <= 1.5:
                if clipped_e is not None:
                    merged[idx][1] = max(ee, clipped_e) if ee is not None else clipped_e
                matched = True
                break
        if not matched:
            merged.append([clipped_s, clipped_e])

    merged.sort(key=lambda iv: iv[0])
    return merged


def normalize_and_sum_locks(
    intervals: List[List[Optional[float]]],
    win_start: float,
    win_end: float,
    open_fallback_end: float,
) -> Tuple[float, int, List[Tuple[float, float, bool]]]:
    """Merge overlapping lock intervals and return (locked_seconds, count, merged_list)."""
    clipped: List[Tuple[float, float, bool]] = []
    for s, e in intervals:
        is_open = e is None
        eff_end = float(e) if e is not None else open_fallback_end
        a = max(float(s), win_start)
        b = min(eff_end, win_end)
        if b > a:
            clipped.append((a, b, is_open and eff_end >= win_end))

    if not clipped:
        return (0.0, 0, [])

    clipped.sort(key=lambda item: item[0])
    merged: List[List[Any]] = [[clipped[0][0], clipped[0][1], clipped[0][2]]]
    for a, b, is_open in clipped[1:]:
        if a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
            merged[-1][2] = merged[-1][2] or is_open
        else:
            merged.append([a, b, is_open])

    total_locked = sum(b - a for a, b, _ in merged)
    return (total_locked, len(merged), [(a, b, bool(o)) for a, b, o in merged])


def compute_window_totals(
    sessions: Dict[str, Any],
    current_key: Optional[str],
    win_start: float,
    win_end: float,
    now_ts: float,
    baselines: Optional[Dict[str, Any]] = None,
) -> WindowTotals:
    """Compute (net_seconds, locked_seconds, gross_seconds, sessions) overlapping [win_start, win_end]."""
    total_gross = 0.0
    total_locked = 0.0
    count = 0
    excluded = extract_baseline_excluded_ranges(baselines, win_start, win_end)

    for key, rec in sessions.items():
        s_start = float(rec["start_ts"])
        if key == current_key and not rec.get("closed"):
            s_end = now_ts
        else:
            s_end = float(rec.get("end_ts") or rec.get("last_seen") or s_start)

        a = max(s_start, win_start)
        b = min(s_end, win_end)
        if b <= a:
            continue

        active_segs = _subtract_ranges(a, b, excluded)
        if not active_segs:
            continue

        count += 1
        for seg_a, seg_b in active_segs:
            gross = seg_b - seg_a
            locked, _, _ = normalize_and_sum_locks(
                rec.get("intervals", []), seg_a, seg_b, s_end
            )
            total_gross += gross
            total_locked += min(locked, gross)

    base_sec = 0.0
    if baselines:
        for entry in baselines.values():
            b_ts = float(entry.get("ts", 0.0))
            if win_start <= b_ts <= win_end:
                base_sec += float(entry.get("net_sec", 0.0))

    total_net = max(0.0, total_gross - total_locked) + base_sec
    return WindowTotals(
        net_seconds=total_net,
        locked_seconds=total_locked,
        gross_seconds=total_gross + base_sec,
        sessions=count,
    )


def compute_session_stats(
    rec: Dict[str, Any], is_current: bool, now_ts: float
) -> SessionRecord:
    start_ts = float(rec["start_ts"])
    end_ts = (
        now_ts
        if (is_current and not rec.get("closed"))
        else float(rec.get("end_ts") or rec.get("last_seen") or start_ts)
    )
    gross = max(0.0, end_ts - start_ts)
    locked, lock_count, _ = normalize_and_sum_locks(
        rec.get("intervals", []), start_ts, end_ts, end_ts
    )
    locked = min(locked, gross)
    net = max(0.0, gross - locked)
    return SessionRecord(
        host=str(rec.get("host", "")),
        session_id=str(rec.get("session_id", "")),
        start_ts=start_ts,
        end_ts=end_ts,
        live=bool(is_current and not rec.get("closed")),
        locked_now=bool(is_current and rec.get("locked") and not rec.get("closed")),
        gross_sec=gross,
        locked_sec=locked,
        net_sec=net,
        lock_count=lock_count,
        intervals=list(rec.get("intervals", [])),
    )
