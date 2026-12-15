"""Card rendering helpers for Today, Period, and Attendo overview cards."""

from typing import Dict

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from xattendo_widget.core.calculator import (
    format_compact_hours,
    format_eta_clock,
    format_hm,
    format_hms,
)
from xattendo_widget.i18n import tr


def set_hover_badge(lbl: Gtk.Label, text: str, badge_class: str) -> None:
    ctx = lbl.get_style_context()
    for cls in (
        "xattendo-hover-badge-green",
        "xattendo-hover-badge-blue",
        "xattendo-hover-badge-amber",
    ):
        ctx.remove_class(cls)
    ctx.add_class(badge_class)
    lbl.set_text(text)
    lbl.show()


def render_today_card(popup) -> None:
    st = popup._render_state
    if st is None:
        return
    lang = popup._lang()
    hovered = popup._card_hovered["today"]
    daily = st["daily"]
    today_net = st["today_net"]
    today_locked = st.get("today_locked", 0.0)
    now_ts = st["now_ts"]
    daily_done_at = st["daily_done_at"]
    live_session = st["live_session"]
    locked_now = st["locked_now"]

    r_ctx = popup.today_right_lbl.get_style_context()
    for cls in (
        "xattendo-pct-pill",
        "xattendo-stat-green",
        "xattendo-stat-amber",
        "xattendo-live-status",
        "locked",
        "idle",
    ):
        r_ctx.remove_class(cls)

    if not hovered:
        if daily.is_off_day:
            r_ctx.add_class("xattendo-stat-amber")
            popup.today_right_lbl.set_text(tr(lang, "off_day_badge"))
        elif daily.done:
            r_ctx.add_class("xattendo-stat-green")
            popup.today_right_lbl.set_text(tr(lang, "daily_done_badge"))
        else:
            r_ctx.add_class("xattendo-pct-pill")
            pct = int(round(max(0.0, min(1.0, daily.fraction)) * 100.0))
            popup.today_right_lbl.set_text(f"{pct}%")

        logged_esc = GLib.markup_escape_text(format_compact_hours(today_net))
        if daily.daily_target_seconds > 0 and not daily.is_off_day:
            target_esc = GLib.markup_escape_text(
                format_compact_hours(daily.daily_target_seconds)
            )
            popup.today_bottom_lbl.set_markup(
                tr(
                    lang,
                    "active_of_target",
                    logged=f"<b>{logged_esc}</b>",
                    target=f"<span foreground='#9AA9C0'>{target_esc}</span>",
                )
            )
        else:
            popup.today_bottom_lbl.set_markup(f"<b>{logged_esc}</b>")
        popup.today_hover_badge.hide()
        if today_locked >= 1.0 or locked_now:
            popup.today_locked_lbl.set_text(
                f"{tr(lang, 'locked_label')} {format_hms(today_locked)}"
            )
            popup.today_locked_icon.show()
            popup.today_locked_lbl.show()
            popup.today_locked_badge.show()
        else:
            popup.today_locked_badge.hide()
        return

    # Hovered state
    popup.today_locked_badge.hide()
    r_ctx.add_class("xattendo-live-status")
    hms = format_hms(today_net)
    if live_session and locked_now:
        r_ctx.add_class("locked")
        popup.today_right_lbl.set_text(tr(lang, "hover_locked_time", time=hms))
    elif live_session:
        popup.today_right_lbl.set_text(tr(lang, "hover_live_time", time=hms))
    else:
        r_ctx.add_class("idle")
        popup.today_right_lbl.set_text(tr(lang, "hover_idle_time", time=hms))

    if daily.is_off_day:
        popup.today_bottom_lbl.set_markup(
            f"<span foreground='#FBD876'><b>{GLib.markup_escape_text(tr(lang, 'off_day_badge'))}</b></span>"
        )
        set_hover_badge(
            popup.today_hover_badge,
            tr(lang, "off_day_badge"),
            "xattendo-hover-badge-amber",
        )
    elif daily.done:
        popup.today_bottom_lbl.set_markup(
            f"<span foreground='#ACF0C9'><b>{GLib.markup_escape_text(tr(lang, 'pace_done_text'))}</b></span>"
        )
        badge_txt = (
            tr(lang, "done_at_badge", time=daily_done_at)
            if daily_done_at
            else tr(lang, "daily_done_badge")
        )
        set_hover_badge(
            popup.today_hover_badge, badge_txt, "xattendo-hover-badge-green"
        )
    else:
        left_txt = tr(
            lang,
            "daily_left_fmt",
            time=format_compact_hours(daily.remaining_today_seconds),
        )
        popup.today_bottom_lbl.set_markup(f"<b>{GLib.markup_escape_text(left_txt)}</b>")
        if locked_now:
            set_hover_badge(
                popup.today_hover_badge,
                tr(lang, "pill_locked"),
                "xattendo-hover-badge-amber",
            )
        elif daily.daily_target_seconds > 0:
            eta_str = format_eta_clock(now_ts, daily.remaining_today_seconds)
            set_hover_badge(
                popup.today_hover_badge,
                tr(lang, "done_at_badge", time=eta_str),
                "xattendo-hover-badge-green",
            )
        else:
            popup.today_hover_badge.hide()


def render_period_card(popup) -> None:
    st = popup._render_state
    if st is None:
        return
    lang = popup._lang()
    hovered = popup._card_hovered["period"]
    p_net = st["p_net"]
    target_h = st["target_h"]
    pct = st["period_pct"]
    left_h = st["left_h"]
    remaining_days = st["remaining_days"]
    p_hours = p_net / 3600.0
    reached = p_hours >= target_h or left_h <= 0.0
    attendo_min_h = st.get("attendo_min_h", 30.0)

    r_ctx = popup.period_right_lbl.get_style_context()
    for cls in ("xattendo-pct-pill", "xattendo-stat-green"):
        r_ctx.remove_class(cls)

    if not hovered:
        if reached:
            r_ctx.add_class("xattendo-stat-green")
            popup.period_right_lbl.set_text(tr(lang, "goal_reached_text"))
        else:
            r_ctx.add_class("xattendo-pct-pill")
            popup.period_right_lbl.set_text(f"{pct:.0f}%")

        logged_esc = GLib.markup_escape_text(format_compact_hours(p_net))
        target_esc = GLib.markup_escape_text(format_compact_hours(target_h * 3600.0))
        min_suffix = ""
        if target_h > attendo_min_h + 0.01:
            min_badge = GLib.markup_escape_text(
                tr(
                    lang,
                    "attendo_min_badge_fmt",
                    min_h=format_compact_hours(attendo_min_h * 3600.0),
                )
            )
            min_suffix = f" <span foreground='#64748B'>({min_badge})</span>"
        popup.period_bottom_lbl.set_markup(
            tr(
                lang,
                "active_of_target",
                logged=f"<b>{logged_esc}</b>",
                target=f"<span foreground='#9AA9C0'>{target_esc}</span>{min_suffix}",
            )
        )
        popup.period_hover_badge.hide()
        return

    # Hovered state
    if reached:
        r_ctx.add_class("xattendo-stat-green")
        popup.period_right_lbl.set_text(tr(lang, "goal_reached_text"))
        popup.period_bottom_lbl.set_markup(
            f"<span foreground='#ACF0C9'><b>{GLib.markup_escape_text(tr(lang, 'goal_reached_text'))}</b></span>"
        )
        set_hover_badge(
            popup.period_hover_badge,
            tr(lang, "daily_done_badge"),
            "xattendo-hover-badge-green",
        )
        return

    r_ctx.add_class("xattendo-pct-pill")
    days_key = "days_left_one" if remaining_days == 1 else "days_left_many"
    popup.period_right_lbl.set_text(tr(lang, days_key, days=remaining_days))

    left_txt = tr(lang, "daily_left_fmt", time=format_compact_hours(left_h * 3600.0))
    popup.period_bottom_lbl.set_markup(f"<b>{GLib.markup_escape_text(left_txt)}</b>")
    if remaining_days > 0:
        avg_sec = (left_h / remaining_days) * 3600.0
        set_hover_badge(
            popup.period_hover_badge,
            tr(lang, "avg_per_day_badge", time=format_compact_hours(avg_sec)),
            "xattendo-hover-badge-blue",
        )
    else:
        popup.period_hover_badge.hide()


def render_attendo_card(popup) -> None:
    st = popup._render_state
    if st is None:
        return
    lang = popup._lang()
    hovered = popup._card_hovered["attendo"]
    att_linked = st["att_linked"]
    counted_days = st["counted_days"]

    ctx = popup.attendo_days_lbl.get_style_context()
    ctx.remove_class("accent")
    ctx.remove_class("done")

    if not att_linked:
        popup.attendo_days_lbl.hide()
        popup.attendo_link_btn.set_label(tr(lang, "link_btn"))
        popup.attendo_link_btn.show()
        return

    popup.attendo_link_btn.hide()
    popup.attendo_days_lbl.show()
    if not hovered:
        popup.attendo_days_lbl.set_text(tr(lang, "days_of_seven", counted=counted_days))
        return

    to_go = max(0, 7 - counted_days)
    if to_go == 0:
        ctx.add_class("done")
        popup.attendo_days_lbl.set_text(tr(lang, "days_of_seven", counted=7))
    else:
        ctx.add_class("accent")
        go_key = "days_to_go_one" if to_go == 1 else "days_to_go_many"
        popup.attendo_days_lbl.set_text(tr(lang, go_key, days=to_go))
