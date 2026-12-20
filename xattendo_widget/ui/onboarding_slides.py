"""Slide builders for the OnboardingWindow quick guide."""

from typing import List

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.core.calculator import campus_now
from xattendo_widget.ui.ring_widget import CountedDaysBar, DayTimeline, ProgressRing


def build_slide_shell(win, preview_widget: Gtk.Widget, bullet_count: int) -> Gtk.Widget:
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    card.get_style_context().add_class("xattendo-guide-card")

    title_lbl = Gtk.Label(xalign=0)
    title_lbl.get_style_context().add_class("xattendo-guide-heading")
    sub_lbl = Gtk.Label(xalign=0)
    sub_lbl.set_line_wrap(True)
    sub_lbl.set_max_width_chars(56)
    sub_lbl.get_style_context().add_class("xattendo-hint")
    card.pack_start(title_lbl, False, False, 0)
    card.pack_start(sub_lbl, False, False, 0)

    preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    preview_box.get_style_context().add_class("xattendo-guide-preview")
    preview_box.pack_start(preview_widget, False, False, 0)
    card.pack_start(preview_box, False, False, 0)

    bullets_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
    bullet_labels: List[Gtk.Label] = []
    for _ in range(bullet_count):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        dot = Gtk.Label(label="•")
        dot.set_valign(Gtk.Align.START)
        dot.get_style_context().add_class("xattendo-guide-bullet-dot")
        lbl = Gtk.Label(xalign=0)
        lbl.set_line_wrap(True)
        lbl.set_max_width_chars(54)
        lbl.get_style_context().add_class("xattendo-guide-bullet")
        row.pack_start(dot, False, False, 0)
        row.pack_start(lbl, True, True, 0)
        bullets_box.pack_start(row, False, False, 0)
        bullet_labels.append(lbl)
    card.pack_start(bullets_box, True, True, 0)

    win._slide_titles.append(title_lbl)
    win._slide_subs.append(sub_lbl)
    win._slide_bullets.append(bullet_labels)
    return card


def build_slide_0(win) -> Gtk.Widget:
    """Slide 0: Top-Bar Pill & Controls."""
    wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

    # Mock live pill
    pill_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    pill_row.set_halign(Gtk.Align.CENTER)
    mock_pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    mock_pill.get_style_context().add_class("xattendo-pill")
    ring = ProgressRing(size=18)
    ring.set_state(0.65, "active")
    ring.set_valign(Gtk.Align.CENTER)
    t_lbl = Gtk.Label(label="02:15:40")
    t_lbl.get_style_context().add_class("xattendo-pill-time")
    eta_lbl = Gtk.Label(label="→ 15:51")
    eta_lbl.get_style_context().add_class("xattendo-pill-eta")
    mock_pill.pack_start(ring, False, False, 0)
    mock_pill.pack_start(t_lbl, False, False, 0)
    mock_pill.pack_start(eta_lbl, False, False, 0)
    pill_row.pack_start(mock_pill, False, False, 0)
    win._ltr_widgets.append(mock_pill)

    # 3 state badges
    states_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    states_row.set_halign(Gtk.Align.CENTER)
    for text, cls in (
        ("● Active", "status-active"),
        ("● Locked", "status-locked"),
        ("✓ Done", "status-active"),
    ):
        lbl = Gtk.Label(label=text)
        lbl.get_style_context().add_class("xattendo-status-pill")
        lbl.get_style_context().add_class(cls)
        states_row.pack_start(lbl, False, False, 0)
    win._ltr_widgets.append(states_row)

    wrap.pack_start(pill_row, False, False, 0)
    wrap.pack_start(states_row, False, False, 0)
    return build_slide_shell(win, wrap, bullet_count=4)


def build_slide_1(win) -> Gtk.Widget:
    """Slide 1: Daily Goal & Finish Time (12:45)."""
    wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

    top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    clock = Gtk.Label(label="03:18:15", xalign=0)
    clock.get_style_context().add_class("xattendo-mini-clock")
    badge = Gtk.Label(label="Done @ 15:51", xalign=1)
    badge.get_style_context().add_class("xattendo-eta-badge")
    top.pack_start(clock, True, True, 0)
    top.pack_end(badge, False, False, 0)
    win._ltr_widgets.append(top)

    bar = Gtk.ProgressBar()
    bar.set_fraction(0.65)
    bar.get_style_context().add_class("xattendo-progress")

    timeline = DayTimeline()
    now_dt = campus_now().replace(hour=13, minute=30, second=0, microsecond=0)
    win_start = now_dt.replace(hour=8, minute=0).timestamp()
    win_end = now_dt.replace(hour=20, minute=0).timestamp()
    segs = [
        (
            now_dt.replace(hour=9, minute=15).timestamp(),
            now_dt.replace(hour=11, minute=45).timestamp(),
        ),
        (now_dt.replace(hour=12, minute=20).timestamp(), now_dt.timestamp()),
    ]
    timeline.set_timeline(
        win_start,
        win_end,
        segs,
        now_dt.timestamp(),
        eta_ts=now_dt.replace(hour=15, minute=51).timestamp(),
    )
    win._ltr_widgets.append(timeline)

    wrap.pack_start(top, False, False, 0)
    wrap.pack_start(bar, False, False, 0)
    wrap.pack_start(timeline, False, False, 0)
    return build_slide_shell(win, wrap, bullet_count=3)


def build_slide_2(win) -> Gtk.Widget:
    """Slide 2: Current Day, Attendo Period & Sessions."""
    wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

    today_strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
    today_strip.get_style_context().add_class("xattendo-today-strip")
    dot = Gtk.Label(label="●")
    dot.get_style_context().add_class("xattendo-today-dot")
    date_lbl = Gtk.Label(label="Saturday, Nov 28", xalign=0)
    date_lbl.get_style_context().add_class("xattendo-today-date")
    day_pill = Gtk.Label(label="Day 4 of 7", xalign=1)
    day_pill.get_style_context().add_class("xattendo-day-pill")
    today_strip.pack_start(dot, False, False, 0)
    today_strip.pack_start(date_lbl, True, True, 0)
    today_strip.pack_end(day_pill, False, False, 0)
    win._ltr_widgets.append(today_strip)

    top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    net_lbl = Gtk.Label(label="9h 41m of 30h", xalign=0)
    net_lbl.get_style_context().add_class("xattendo-mono-sm")
    pct_lbl = Gtk.Label(label="32%", xalign=1)
    pct_lbl.get_style_context().add_class("xattendo-pct-pill")
    top.pack_start(net_lbl, True, True, 0)
    top.pack_end(pct_lbl, False, False, 0)
    win._ltr_widgets.append(top)

    bar = Gtk.ProgressBar()
    bar.set_fraction(0.32)
    bar.get_style_context().add_class("xattendo-progress")

    days_bar = CountedDaysBar()
    days_bar.set_days(3, 7, current_day=4, today_done=False)
    win._ltr_widgets.append(days_bar)

    wrap.pack_start(today_strip, False, False, 0)
    wrap.pack_start(top, False, False, 0)
    wrap.pack_start(bar, False, False, 0)
    wrap.pack_start(days_bar, False, False, 2)
    return build_slide_shell(win, wrap, bullet_count=3)


def build_slide_3(win) -> Gtk.Widget:
    """Slide 3: Link Your Accounts (Works With Any Browser)."""
    wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

    pills_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    pills_row.set_halign(Gtk.Align.CENTER)
    p1 = Gtk.Label(label="Attendo: ✓ Linked")
    p1.get_style_context().add_class("xattendo-login-pill")
    p1.get_style_context().add_class("linked")
    p2 = Gtk.Label(label="42 Intra: ✓ Linked")
    p2.get_style_context().add_class("xattendo-login-pill")
    p2.get_style_context().add_class("linked")
    pills_row.pack_start(p1, False, False, 0)
    pills_row.pack_start(p2, False, False, 0)
    win._ltr_widgets.append(pills_row)

    win.slide_login_btn = Gtk.Button()
    win.slide_login_btn.get_style_context().add_class("xattendo-btn-primary")
    win.slide_login_btn.set_halign(Gtk.Align.CENTER)
    win.slide_login_btn.connect("clicked", lambda *_: win.on_open_web_login("both"))

    win.slide_calibration_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    win.slide_calibration_box.get_style_context().add_class(
        "xattendo-calibration-banner"
    )
    win.slide_calibration_box.set_no_show_all(True)
    win.slide_calibration_lbl = Gtk.Label(xalign=0)
    win.slide_calibration_lbl.set_line_wrap(True)
    win.slide_calibration_lbl.set_max_width_chars(50)
    win.slide_calibration_lbl.get_style_context().add_class("xattendo-calibration-desc")
    win.slide_calibration_box.pack_start(win.slide_calibration_lbl, False, False, 0)

    wrap.pack_start(pills_row, False, False, 0)
    wrap.pack_start(win.slide_login_btn, False, False, 0)
    wrap.pack_start(win.slide_calibration_box, False, False, 0)
    return build_slide_shell(win, wrap, bullet_count=3)
