"""Simulated local and linked account state generator for --simulate modes."""

import datetime
from typing import Optional, Tuple

from xattendo_widget.core.formatting import campus_now, campus_zone
from xattendo_widget.core.period import attendo_period_bounds
from xattendo_widget.models import (
    AttendanceDay,
    AttendancePeriod,
    LinkedAccountsState,
    LocalTrackerSnapshot,
    LockPeriod,
    SessionRecord,
    WindowTotals,
)


def build_simulated_local_and_linked(
    mode: str,
    now_ts: Optional[float] = None,
) -> Tuple[LocalTrackerSnapshot, LinkedAccountsState]:
    """Build deterministic simulated snapshots for --simulate active|locked|done|unlinked."""
    ts = now_ts if now_ts is not None else datetime.datetime.now().timestamp()
    cur_dt = campus_now(datetime.datetime.fromtimestamp(ts, campus_zone()))
    today = cur_dt.date()
    today_iso = today.isoformat()
    p_start, p_end = attendo_period_bounds(cur_dt)

    if mode == "done":
        n_prior = 4
        prior_hours = 24.0
        today_net = 6 * 3600 + 42 * 60 + 18
        today_locked = 24 * 60 + 10
        period_net = 30 * 3600 + 24 * 60
        week_net = 30 * 3600 + 24 * 60
        month_net = 72 * 3600 + 15 * 60
        locked_now = False
    else:
        n_prior = 3
        prior_hours = 18.0
        # 2h 06m 11s (2.10h) -> 70% of 3.00h daily average target (12h left / 4 days)
        today_net = 2 * 3600 + 6 * 60 + 11
        today_locked = 32 * 60 + 15
        period_net = 20 * 3600 + 6 * 60 + 11 if mode != "unlinked" else today_net
        week_net = 24 * 3600 + 10 * 60 if mode != "unlinked" else today_net
        month_net = 68 * 3600 + 24 * 60 if mode != "unlinked" else today_net
        locked_now = mode == "locked"

    if today != p_start + datetime.timedelta(days=n_prior):
        p_start = today - datetime.timedelta(days=n_prior)
        p_end = p_start + datetime.timedelta(days=6)

    today_gross = today_net + today_locked
    sess_start = ts - today_gross
    cur_sess = SessionRecord(
        host="c3r3p4.1337.ma",
        session_id="c21",
        start_ts=sess_start,
        end_ts=ts,
        live=True,
        locked_now=locked_now,
        gross_sec=today_gross,
        locked_sec=today_locked,
        net_sec=today_net,
        lock_count=3,
        intervals=[[sess_start + 1200, sess_start + 1200 + today_locked]],
    )
    locks = [
        LockPeriod(
            start=(cur_dt - datetime.timedelta(hours=1, minutes=45)).isoformat(),
            end=(cur_dt - datetime.timedelta(hours=1, minutes=30)).isoformat(),
            seconds=15 * 60,
            ongoing=False,
        ),
        LockPeriod(
            start=(cur_dt - datetime.timedelta(minutes=45)).isoformat(),
            end=(cur_dt - datetime.timedelta(minutes=27, seconds=45)).isoformat(),
            seconds=17 * 60 + 15,
            ongoing=locked_now,
        ),
    ]

    local = LocalTrackerSnapshot(
        now_ts=ts,
        current_session=cur_sess,
        today=WindowTotals(today_net, today_locked, today_gross, 1),
        period_start=p_start.isoformat(),
        period_end=p_end.isoformat(),
        period=WindowTotals(today_net, today_locked, today_gross, 1),
        week=WindowTotals(today_net, today_locked, today_gross, 1),
        month=WindowTotals(today_net, today_locked, today_gross, 1),
        today_locks=locks,
        recent_sessions=[cur_sess],
    )

    if mode == "unlinked":
        linked = LinkedAccountsState(
            attendo_linked=False,
            attendo_error="Sign in to 1337 Attendo",
            intra_linked=False,
            intra_error="Sign in to 42 Intra",
            fetched_at=ts,
        )
        return (local, linked)

    if mode == "done":
        prior_hours = 24.0
        cur_days = [
            AttendanceDay(
                date=(p_start + datetime.timedelta(days=0)).isoformat(),
                hours=6.0,
                counted=True,
            ),
            AttendanceDay(
                date=(p_start + datetime.timedelta(days=1)).isoformat(),
                hours=6.0,
                counted=True,
            ),
            AttendanceDay(
                date=(p_start + datetime.timedelta(days=2)).isoformat(),
                hours=6.0,
                counted=True,
            ),
            AttendanceDay(
                date=(p_start + datetime.timedelta(days=3)).isoformat(),
                hours=6.0,
                counted=True,
            ),
        ]
    else:
        prior_hours = 18.0
        cur_days = [
            AttendanceDay(
                date=(p_start + datetime.timedelta(days=0)).isoformat(),
                hours=6.0,
                counted=True,
            ),
            AttendanceDay(
                date=(p_start + datetime.timedelta(days=1)).isoformat(),
                hours=6.0,
                counted=True,
            ),
            AttendanceDay(
                date=(p_start + datetime.timedelta(days=2)).isoformat(),
                hours=6.0,
                counted=True,
            ),
        ]

    cur_period = AttendancePeriod(
        label="Current period",
        start=p_start.isoformat(),
        end=p_end.isoformat(),
        total=prior_hours,
        days=cur_days,
    )
    prev_period = AttendancePeriod(
        label="Previous period",
        start=(p_start - datetime.timedelta(days=7)).isoformat(),
        end=(p_start - datetime.timedelta(days=1)).isoformat(),
        total=32.0,
        days=[
            AttendanceDay(
                date=(p_start - datetime.timedelta(days=7 - i)).isoformat(),
                hours=5.0,
                counted=True,
            )
            for i in range(7)
        ],
    )

    linked = LinkedAccountsState(
        attendo_linked=True,
        intra_linked=True,
        login="ael-biss",
        target_hours=30.0,
        current_period=cur_period,
        previous_period=prev_period,
        attendo_live_seconds=today_net,
        attendo_recorded_today_seconds=None,
        intra_today_seconds=today_gross,
        intra_yesterday_seconds=6 * 3600,
        intra_period_seconds=period_net,
        intra_week_seconds=week_net,
        intra_month_seconds=month_net,
        intra_daily={today_iso: today_gross},
        fetched_at=ts,
    )
    return (local, linked)
