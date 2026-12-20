"""Content update and language application helpers for PopupWindow."""

import datetime
from typing import Optional

from xattendo_widget import __version__
from xattendo_widget.core.calculator import (
    calculate_daily_average_target,
    campus_now,
    campus_today,
    compute_current_period_day,
    compute_effective_today_metrics,
    compute_period_skipped_indices,
    format_compact_hours,
    format_hm,
    format_hms,
    merge_period_progress,
    resolve_effective_period_target,
)
from xattendo_widget.i18n import format_short_date, is_rtl, tr
from xattendo_widget.models import LinkedAccountsState, LocalTrackerSnapshot
from xattendo_widget.ui.popup.cards import (
    render_attendo_card,
    render_period_card,
    render_today_card,
)
from xattendo_widget.ui.styles import apply_rtl_layout


def apply_popup_language(popup, lang: str) -> None:
    ltr_list = [
        popup.sub_lbl,
        popup.today_right_lbl,
        popup.today_bottom_lbl,
        popup.today_hover_badge,
        popup.today_locked_badge,
        popup.period_right_lbl,
        popup.period_bottom_lbl,
        popup.period_hover_badge,
        popup.attendo_val_lbl,
        popup.attendo_days_lbl,
        popup.days_bar,
        popup.update_req_ver_pill,
    ]
    if popup.settings_panel is not None:
        ltr_list.append(popup.settings_panel)
    apply_rtl_layout(
        popup,
        is_rtl(lang),
        ltr_widgets=tuple(ltr_list),
    )
    if popup.settings_panel is not None:
        popup.settings_panel.apply_language(lang)
    popup.title_lbl.set_text(tr(lang, "logtime_title"))
    popup.hero_title_lbl.set_text(
        "Today's active time" if lang == "en" else tr(lang, "todays_active_time")
    )
    popup.attendo_title_lbl.set_text(tr(lang, "attendo_this_week_title"))
    popup.refresh_icon_btn.set_tooltip_text(tr(lang, "refresh"))
    popup.settings_icon_btn.set_tooltip_text(tr(lang, "settings"))
    popup.update_req_title_lbl.set_text(tr(lang, "update_required_title"))
    popup.update_req_desc_lbl.set_text(tr(lang, "update_required_desc"))
    if popup._pending_update is not None:
        popup.set_pending_update(popup._pending_update)
    popup._update_pin_button()
    popup._render_today_card()
    popup._render_period_card()
    popup._render_attendo_card()
    update_calibration_banner(popup, popup._last_local, popup._last_linked)


def update_calibration_banner(
    popup,
    local: Optional[LocalTrackerSnapshot],
    linked: Optional[LinkedAccountsState],
) -> None:
    if not hasattr(popup, "calibration_banner_box"):
        return
    lang = popup._lang()
    show = bool(
        local is not None
        and local.calibration_pending
        and (local.calibration_ready_to_snapshot or not local.calibration_dismissed)
    )
    if not show:
        popup.calibration_banner_box.hide()
        return
    if local is not None and local.calibration_ready_to_snapshot:
        popup.calibration_title_lbl.set_text(tr(lang, "calibration_ready_title"))
        popup.calibration_desc_lbl.set_text(tr(lang, "calibration_ready_body"))
        popup.calibration_action_btn.set_label(tr(lang, "calibration_sync_btn"))
    else:
        popup.calibration_title_lbl.set_text(tr(lang, "calibration_banner_title"))
        popup.calibration_desc_lbl.set_text(tr(lang, "calibration_banner_body"))
        popup.calibration_action_btn.set_label(tr(lang, "calibration_later_btn"))
    popup.calibration_banner_box.show()
    for child in popup.calibration_banner_box.get_children():
        child.show_all()


def update_popup_content(
    popup,
    local: Optional[LocalTrackerSnapshot],
    linked: Optional[LinkedAccountsState],
    daily_done_at: Optional[str] = None,
) -> None:
    popup._last_local = local
    popup._last_linked = linked
    lang = popup._lang()
    cfg = popup.config_service.config
    if local is None:
        return

    cur = local.current_session
    parts = []
    if linked and linked.login:
        parts.append(linked.login)
    if cur and cur.host:
        parts.append(cur.host.split(".")[0])
    popup.sub_lbl.set_text(" · ".join(parts) if parts else "x11")

    # Status pill
    s_ctx = popup.status_pill.get_style_context()
    s_ctx.remove_class("status-active")
    s_ctx.remove_class("status-locked")
    live_session = bool(cur and cur.live)
    locked_now = bool(live_session and cur.locked_now)
    if live_session:
        if locked_now:
            s_ctx.add_class("status-locked")
            popup.status_pill.set_text(f"● {tr(lang, 'status_locked').capitalize()}")
        else:
            s_ctx.add_class("status-active")
            popup.status_pill.set_text(f"● {tr(lang, 'status_active').capitalize()}")
    else:
        popup.status_pill.set_text(f"● {tr(lang, 'status_idle').capitalize()}")

    # Today Strip & Daily Target
    today_net, _today_gross, today_locked = compute_effective_today_metrics(
        local, linked
    )
    daily = calculate_daily_average_target(
        local,
        linked,
        today_net,
        fallback_target_hours=cfg.period_target_hours,
        manual_daily_target_enabled=cfg.manual_daily_target_enabled,
        manual_daily_target_minutes=cfg.manual_daily_target_minutes,
        off_weekdays=cfg.off_weekdays,
        skipped_dates=cfg.skipped_dates,
        manual_daily_targets=cfg.manual_daily_targets,
        skip_off_days_in_period=True,
        date_daily_targets=cfg.date_daily_targets,
        unskipped_dates=cfg.unskipped_dates,
    )
    day_num, total_days, today_counted = compute_current_period_day(local, linked)
    popup.today_date_lbl.set_text(
        format_short_date(
            campus_now(datetime.datetime.fromtimestamp(local.now_ts)), lang
        )
    )
    popup.today_day_pill.set_text(
        tr(lang, "day_of_period_pill", day=day_num, total=total_days)
    )
    for w in (popup.today_dot_lbl, popup.today_day_pill):
        w_ctx = w.get_style_context()
        w_ctx.remove_class("done")
        w_ctx.remove_class("off-day")
        if daily.is_off_day:
            w_ctx.add_class("off-day")
        elif daily.done or today_counted:
            w_ctx.add_class("done")

    popup.daily_progress.set_state(
        daily.fraction,
        complete=bool(daily.done and not daily.is_off_day),
        off_day=bool(daily.is_off_day),
    )

    # Attendo Period
    p_net, target_h, p_start, p_end, pct, left_h = merge_period_progress(
        local.period.net_seconds,
        today_net,
        linked,
        fallback_target_hours=cfg.period_target_hours,
        default_start=local.period_start,
        default_end=local.period_end,
    )
    _eff_h, attendo_min_h = resolve_effective_period_target(
        cfg.period_target_hours, linked
    )
    popup.period_range_lbl.set_text(
        tr(
            lang,
            "attendo_period_range",
            start=p_start[5:10] if p_start else "—",
            end=p_end[5:10] if p_end else "—",
        )
    )
    p_hours = p_net / 3600.0
    popup.period_progress.set_state(
        max(0.0, min(1.0, pct / 100.0)),
        complete=bool(p_hours >= target_h or left_h <= 0.0),
    )

    # 1337 Attendo · this week
    skipped_indices = compute_period_skipped_indices(
        p_start,
        off_weekdays=cfg.off_weekdays,
        skipped_dates=cfg.skipped_dates,
        unskipped_dates=cfg.unskipped_dates,
    )
    start_date: Optional[datetime.date] = None
    if p_start and len(p_start) >= 10:
        try:
            start_date = datetime.date.fromisoformat(p_start[:10])
        except ValueError:
            start_date = None
    start_wd = start_date.weekday() if start_date is not None else 0
    day_labels = [tr(lang, f"wd_short_{(start_wd + i) % 7}") for i in range(7)]

    today_date = campus_now(datetime.datetime.fromtimestamp(local.now_ts)).date()
    attendo_days_by_iso = {}
    if linked and linked.attendo_linked and linked.current_period:
        for d in linked.current_period.days:
            if d.date:
                attendo_days_by_iso[d.date[:10]] = d

    day_hours = []
    day_counted_flags = []
    day_slot_meta = []
    for i in range(7):
        slot_date = (
            (start_date + datetime.timedelta(days=i))
            if start_date is not None
            else None
        )
        slot_iso = slot_date.isoformat() if slot_date is not None else ""
        is_today_slot = (i == day_num - 1) or (
            slot_date is not None and slot_date == today_date
        )
        is_future_slot = (
            slot_date is not None and slot_date > today_date
            if start_date is not None
            else (i > day_num - 1)
        )
        rec = attendo_days_by_iso.get(slot_iso)
        if is_today_slot:
            hrs = today_net / 3600.0
            is_cnt = bool((daily.done and not daily.is_off_day) or today_counted or (rec and rec.counted))
        elif rec is not None:
            hrs = float(rec.hours)
            is_cnt = bool(rec.counted)
        elif not is_future_slot and linked and linked.intra_daily and slot_iso in linked.intra_daily:
            hrs = float(linked.intra_daily[slot_iso]) / 3600.0
            is_cnt = False
        elif is_future_slot:
            hrs = None
            is_cnt = False
        else:
            hrs = 0.0
            is_cnt = False
        day_hours.append(hrs)
        day_counted_flags.append(is_cnt)
        day_slot_meta.append(
            {
                "label": day_labels[i],
                "date": slot_iso,
                "hours": hrs,
                "counted": is_cnt,
                "is_today": is_today_slot,
                "is_future": is_future_slot,
                "is_off": i in skipped_indices,
            }
        )

    att_linked = bool(linked and linked.attendo_linked)
    attendo_total_h = 0.0
    if att_linked and linked and linked.current_period:
        cp = linked.current_period
        counted_days = cp.counted_days
        attendo_total_h = float(cp.total)
        popup.attendo_val_lbl.set_text(format_compact_hours(cp.total * 3600.0))
        popup.days_bar.set_days(
            counted_days,
            7,
            current_day=day_num,
            today_done=bool((daily.done and not daily.is_off_day) or today_counted),
            skipped_indices=skipped_indices,
            day_labels=day_labels,
            day_hours=day_hours,
            day_counted=day_counted_flags,
        )
    elif att_linked:
        counted_days = 0
        popup.attendo_val_lbl.set_text(format_compact_hours(0.0))
        popup.days_bar.set_days(
            0,
            7,
            current_day=day_num,
            today_done=bool(daily.done and not daily.is_off_day),
            skipped_indices=skipped_indices,
            day_labels=day_labels,
            day_hours=day_hours,
            day_counted=day_counted_flags,
        )
    else:
        counted_days = 0
        popup.attendo_val_lbl.set_text("—")
        popup.days_bar.set_days(
            0,
            7,
            current_day=day_num,
            today_done=bool(daily.done and not daily.is_off_day),
            skipped_indices=skipped_indices,
            day_labels=day_labels,
            day_hours=day_hours,
            day_counted=day_counted_flags,
        )

    popup._render_state = {
        "daily": daily,
        "today_net": today_net,
        "today_locked": today_locked,
        "show_locked_time": bool(cfg.show_locked_time),
        "now_ts": local.now_ts,
        "daily_done_at": daily_done_at,
        "live_session": live_session,
        "locked_now": locked_now,
        "p_net": p_net,
        "target_h": target_h,
        "attendo_min_h": attendo_min_h,
        "period_pct": pct,
        "left_h": left_h,
        "remaining_days": daily.remaining_days,
        "att_linked": att_linked,
        "counted_days": counted_days,
        "attendo_total_h": attendo_total_h,
        "day_slots": day_slot_meta,
    }
    render_today_card(popup)
    render_period_card(popup)
    render_attendo_card(popup)
    update_calibration_banner(popup, local, linked)
