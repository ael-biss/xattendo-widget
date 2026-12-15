"""Tab row and summary renderers for HistoryWindow."""

import datetime
from typing import List, Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.core.calculator import (
    campus_today,
    compute_effective_today_metrics,
    format_compact_hours,
    format_hm,
    format_hms,
    merge_period_progress,
)
from xattendo_widget.i18n import is_rtl, tr
from xattendo_widget.models import LinkedAccountsState, LocalTrackerSnapshot
from xattendo_widget.ui.styles import apply_rtl_layout

SESSION_COLUMNS = [
    ("col_date", 96, True),
    ("col_host", 110, True),
    ("col_start", 82, True),
    ("col_end", 82, True),
    ("col_net", 88, True),
    ("col_locked", 88, True),
    ("col_gross", 88, True),
]

PERIOD_COLUMNS = [
    ("col_date", 120, True),
    ("col_period", 160, False),
    ("col_hours", 120, True),
    ("col_status", 120, False),
]

LOCK_COLUMNS = [
    ("col_locked_at", 110, True),
    ("col_unlocked_at", 110, True),
    ("col_duration", 110, True),
    ("col_status", 120, False),
]


def _pack_table_row(
    rows_box: Gtk.Box,
    values: List[str],
    columns: List[Tuple[str, int, bool]],
    lang: str,
    *,
    is_today: bool = False,
    alt_row: bool = False,
) -> None:
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    rctx = row.get_style_context()
    rctx.add_class("xattendo-sched-row")
    if is_today:
        rctx.add_class("xattendo-sched-row-today")
    elif alt_row:
        rctx.add_class("xattendo-sched-row-alt")

    ltr_cells: List[Gtk.Widget] = []
    for col_idx, val in enumerate(values):
        _, width, is_mono = columns[col_idx]
        cell = Gtk.Label(label=val, xalign=0.5)
        if is_mono:
            ltr_cells.append(cell)
        cell.set_size_request(width, -1)
        cell.get_style_context().add_class(
            "xattendo-sched-cell-mono" if is_mono else "xattendo-sched-cell"
        )
        row.pack_start(cell, True, True, 0)
    apply_rtl_layout(row, is_rtl(lang), ltr_widgets=ltr_cells)
    rows_box.pack_start(row, False, False, 0)


def _pack_empty_hint(rows_box: Gtk.Box, text: str) -> None:
    lbl = Gtk.Label(label=text)
    lbl.get_style_context().add_class("xattendo-hint")
    rows_box.pack_start(lbl, False, False, 20)


def render_sessions(win, lang: str) -> None:
    local: Optional[LocalTrackerSnapshot] = win._local
    sessions = local.recent_sessions if local else []
    win.summary_title.set_text(tr(lang, "tab_sessions").upper())
    if local:
        today_net, _today_gross, today_locked = compute_effective_today_metrics(
            local, win._linked
        )
        win.summary_detail.set_text(
            tr(
                lang,
                "sessions_summary_fmt",
                net=format_hms(today_net),
                locked=format_hms(today_locked),
                count=len(sessions),
            )
        )
    else:
        win.summary_detail.set_text(tr(lang, "no_sessions_data"))
    win.summary_progress.hide()

    if not sessions:
        _pack_empty_hint(win.rows_box, tr(lang, "no_sessions_data"))
        return

    for idx, s in enumerate(sessions):
        date_s = datetime.datetime.fromtimestamp(s.start_ts).strftime("%Y-%m-%d")
        start_s = datetime.datetime.fromtimestamp(s.start_ts).strftime("%H:%M:%S")
        end_s = (
            tr(lang, "status_live")
            if s.live
            else datetime.datetime.fromtimestamp(s.end_ts).strftime("%H:%M:%S")
        )
        host_s = s.host.split(".")[0]
        values = [
            date_s,
            host_s,
            start_s,
            end_s,
            format_hms(s.net_sec),
            format_hms(s.locked_sec),
            format_hms(s.gross_sec),
        ]
        _pack_table_row(
            win.rows_box,
            values,
            SESSION_COLUMNS,
            lang,
            is_today=s.live,
            alt_row=(idx % 2 == 1),
        )


def render_periods(win, lang: str) -> None:
    linked: Optional[LinkedAccountsState] = win._linked
    local: Optional[LocalTrackerSnapshot] = win._local
    periods = []
    if linked:
        if linked.current_period:
            periods.append(linked.current_period)
        if linked.previous_period:
            periods.append(linked.previous_period)

    local_p_sec = local.period.net_seconds if local else 0.0
    local_t_sec = compute_effective_today_metrics(local, linked)[0] if local else 0.0
    p_net, target_h, p_start, p_end, pct, _ = merge_period_progress(
        local_p_sec,
        local_t_sec,
        linked,
        fallback_target_hours=win.config_service.config.period_target_hours,
        default_start=local.period_start if local else "",
        default_end=local.period_end if local else "",
    )
    cp = linked.current_period if linked else None
    win.summary_title.set_text(
        f"{tr(lang, 'current_period_card')} ({p_start} → {p_end})"
    )
    win.summary_detail.set_text(
        tr(
            lang,
            "period_summary_fmt",
            total=format_compact_hours(p_net),
            target=format_compact_hours(target_h * 3600.0),
            counted=cp.counted_days if cp else 0,
        )
    )
    win.summary_progress.set_fraction(max(0.0, min(1.0, pct / 100.0)))
    win.summary_progress.show()

    if not periods:
        _pack_empty_hint(win.rows_box, tr(lang, "no_periods_data"))
        return

    today_iso = campus_today().isoformat()
    row_idx = 0
    for period in periods:
        for d in sorted(period.days, key=lambda x: x.date, reverse=True):
            is_today = d.date == today_iso
            values = [
                f"★ {d.date}" if is_today else d.date,
                period.label,
                format_compact_hours(d.hours * 3600.0),
                tr(lang, "status_counted" if d.counted else "status_not_counted"),
            ]
            _pack_table_row(
                win.rows_box,
                values,
                PERIOD_COLUMNS,
                lang,
                is_today=is_today,
                alt_row=(row_idx % 2 == 1),
            )
            row_idx += 1


def render_locks(win, lang: str) -> None:
    local: Optional[LocalTrackerSnapshot] = win._local
    locks = local.today_locks if local else []
    total_locked = local.today.locked_seconds if local else 0.0
    win.summary_title.set_text(
        f"{tr(lang, 'tab_locks').upper()} · {campus_today().isoformat()}"
    )
    win.summary_detail.set_text(
        tr(lang, "lock_summary_fmt", total=format_hm(total_locked), count=len(locks))
    )
    win.summary_progress.hide()

    if not locks:
        _pack_empty_hint(win.rows_box, tr(lang, "no_locks_day"))
        return

    for idx, lp in enumerate(reversed(locks)):
        start_str = lp.start[11:19] if len(lp.start) >= 19 else lp.start
        end_str = (
            "—" if lp.ongoing else (lp.end[11:19] if len(lp.end) >= 19 else lp.end)
        )
        values = [
            start_str,
            end_str,
            format_hms(lp.seconds),
            tr(lang, "status_ongoing" if lp.ongoing else "status_completed"),
        ]
        _pack_table_row(
            win.rows_box, values, LOCK_COLUMNS, lang, alt_row=(idx % 2 == 1)
        )
