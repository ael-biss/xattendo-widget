"""Page and chrome layout builders for PopupWindow."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget import __version__, is_dev_version
from xattendo_widget.constants import ATTENDO_LOGIN_URL
from xattendo_widget.ui.ring_widget import CountedDaysBar, HeaderIcon, HoverProgressBar


def build_popup_chrome(popup) -> None:
    popup.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    popup.card.get_style_context().add_class("xattendo-card")
    popup.card.set_size_request(360, -1)
    popup.add(popup.card)

    # 1. Main Header (shown on Overview & Update; swapped for Settings header on Settings)
    popup.main_header_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    popup.main_header_wrap.set_no_show_all(True)
    popup.main_header_wrap.set_margin_start(15)
    popup.main_header_wrap.set_margin_end(15)
    popup.main_header_wrap.set_margin_top(15)

    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
    badge_42 = Gtk.Label(label="42")
    badge_42.get_style_context().add_class("xattendo-badge-42")
    badge_42.set_valign(Gtk.Align.CENTER)
    header.pack_start(badge_42, False, False, 0)

    title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    popup.title_lbl = Gtk.Label(xalign=0)
    popup.title_lbl.get_style_context().add_class("xattendo-title")
    title_row.pack_start(popup.title_lbl, False, False, 0)
    popup.dev_badge = None
    if is_dev_version(__version__):
        popup.dev_badge = Gtk.Label(label="DEV")
        popup.dev_badge.set_direction(Gtk.TextDirection.LTR)
        popup.dev_badge.set_valign(Gtk.Align.CENTER)
        popup.dev_badge.set_tooltip_text(f"v{__version__}")
        popup.dev_badge.get_style_context().add_class("xattendo-dev-badge")
        title_row.pack_start(popup.dev_badge, False, False, 0)

    popup.sub_lbl = Gtk.Label(label="—", xalign=0)
    popup.sub_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.sub_lbl.get_style_context().add_class("xattendo-subtitle")
    title_col.pack_start(title_row, False, False, 0)
    title_col.pack_start(popup.sub_lbl, False, False, 0)
    header.pack_start(title_col, True, True, 0)

    popup.settings_icon = HeaderIcon("settings", size=15)
    popup.settings_icon_btn = Gtk.Button()
    popup.settings_icon_btn.add(popup.settings_icon)
    popup.settings_icon_btn.get_style_context().add_class("xattendo-header-icon-btn")
    popup.settings_icon_btn.set_valign(Gtk.Align.CENTER)
    popup.settings_icon_btn.connect("clicked", popup._on_settings_clicked)
    header.pack_end(popup.settings_icon_btn, False, False, 0)

    popup.refresh_icon = HeaderIcon("refresh", size=15)
    popup.refresh_icon_btn = Gtk.Button()
    popup.refresh_icon_btn.add(popup.refresh_icon)
    popup.refresh_icon_btn.get_style_context().add_class("xattendo-header-icon-btn")
    popup.refresh_icon_btn.set_valign(Gtk.Align.CENTER)
    popup.refresh_icon_btn.connect("clicked", lambda *_: popup.on_refresh())
    header.pack_end(popup.refresh_icon_btn, False, False, 0)

    popup.pin_icon = HeaderIcon("pin", size=15)
    popup.pin_icon_btn = Gtk.Button()
    popup.pin_icon_btn.add(popup.pin_icon)
    popup.pin_icon_btn.get_style_context().add_class("xattendo-header-icon-btn")
    popup.pin_icon_btn.set_valign(Gtk.Align.CENTER)
    popup.pin_icon_btn.connect("clicked", popup._on_pin_clicked)
    header.pack_end(popup.pin_icon_btn, False, False, 0)

    popup.status_pill = Gtk.Label(label="● Active")
    popup.status_pill.get_style_context().add_class("xattendo-status-pill")
    popup.status_pill.set_valign(Gtk.Align.CENTER)
    header.pack_end(popup.status_pill, False, False, 2)

    popup.main_header_wrap.pack_start(header, False, False, 0)
    header.show_all()
    popup.card.pack_start(popup.main_header_wrap, False, False, 0)

    # 2. Content Stack: 'overview' | 'settings' | 'update'
    popup.stack = Gtk.Stack()
    popup.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
    popup.stack.set_transition_duration(190)
    popup.stack.set_interpolate_size(True)
    popup.stack.set_hhomogeneous(False)
    popup.stack.set_vhomogeneous(False)

    overview_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    overview_wrap.set_margin_start(15)
    overview_wrap.set_margin_end(15)
    overview_wrap.set_margin_top(11)
    overview_wrap.set_margin_bottom(15)
    overview_wrap.pack_start(build_overview_page(popup), True, True, 0)
    popup.stack.add_named(overview_wrap, "overview")

    if popup.settings_panel is not None:
        popup.settings_panel.on_close_panel = lambda: popup._switch_page("overview")
        popup.settings_panel.on_hide_host = popup.hide
        popup.settings_panel._get_parent_window_cb = lambda: popup
        popup.settings_panel._host_open_cb = lambda lnk, loc: popup.open_near(
            popup._anchor_window or popup, loc, lnk, page="settings"
        )
        popup.settings_panel._host_close_cb = lambda: (
            popup._switch_page("overview")
            if popup._active_page == "settings"
            else popup.hide()
        )
        popup.settings_panel._host_visible_cb = lambda: (
            popup.get_visible() and popup._active_page == "settings"
        )
        popup.settings_panel._host_contains_cb = popup.contains_screen_point
        popup.stack.add_named(popup.settings_panel, "settings")

    update_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    update_wrap.set_margin_start(15)
    update_wrap.set_margin_end(15)
    update_wrap.set_margin_top(11)
    update_wrap.set_margin_bottom(12)
    update_wrap.pack_start(build_update_page(popup), True, True, 0)
    popup.stack.add_named(update_wrap, "update")

    popup.card.pack_start(popup.stack, True, True, 0)


def build_overview_page(popup) -> Gtk.Widget:
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

    # Optional Update Banner (shown only when non-mandatory update is available)
    popup.update_banner_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    popup.update_banner_box.get_style_context().add_class("xattendo-update-banner")
    popup.update_banner_box.set_no_show_all(True)
    popup.update_banner_lbl = Gtk.Label(xalign=0)
    popup.update_banner_lbl.get_style_context().add_class("xattendo-field-label")
    popup.update_banner_btn = Gtk.Button()
    popup.update_banner_btn.get_style_context().add_class("xattendo-btn-primary")
    popup.update_banner_btn.connect("clicked", lambda *_: popup._start_update())
    popup.update_banner_box.pack_start(popup.update_banner_lbl, True, True, 0)
    popup.update_banner_box.pack_end(popup.update_banner_btn, False, False, 0)
    page.pack_start(popup.update_banner_box, False, False, 0)

    # Optional Calibration Banner (first-install mid-day or manual re-calibration)
    popup.calibration_banner_box = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL, spacing=6
    )
    popup.calibration_banner_box.get_style_context().add_class(
        "xattendo-calibration-banner"
    )
    popup.calibration_banner_box.set_no_show_all(True)
    cal_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    popup.calibration_title_lbl = Gtk.Label(xalign=0)
    popup.calibration_title_lbl.get_style_context().add_class(
        "xattendo-calibration-title"
    )
    popup.calibration_action_btn = Gtk.Button()
    popup.calibration_action_btn.get_style_context().add_class("xattendo-btn")
    popup.calibration_action_btn.connect(
        "clicked", lambda *_: popup._on_calibration_banner_action()
    )
    cal_hdr.pack_start(popup.calibration_title_lbl, True, True, 0)
    cal_hdr.pack_end(popup.calibration_action_btn, False, False, 0)
    popup.calibration_desc_lbl = Gtk.Label(xalign=0)
    popup.calibration_desc_lbl.set_line_wrap(True)
    popup.calibration_desc_lbl.set_max_width_chars(38)
    popup.calibration_desc_lbl.get_style_context().add_class(
        "xattendo-calibration-desc"
    )
    popup.calibration_banner_box.pack_start(cal_hdr, False, False, 0)
    popup.calibration_banner_box.pack_start(popup.calibration_desc_lbl, False, False, 0)
    page.pack_start(popup.calibration_banner_box, False, False, 0)

    # Current Day Strip: ● Saturday, Nov 28   [Day 4 of 7]
    today_strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
    today_strip.get_style_context().add_class("xattendo-today-strip")
    popup.today_dot_lbl = Gtk.Label(label="●")
    popup.today_dot_lbl.get_style_context().add_class("xattendo-today-dot")
    popup.today_dot_lbl.set_valign(Gtk.Align.CENTER)
    popup.today_date_lbl = Gtk.Label(label="—", xalign=0)
    popup.today_date_lbl.get_style_context().add_class("xattendo-today-date")
    popup.today_day_pill = Gtk.Label(label="", xalign=1)
    popup.today_day_pill.get_style_context().add_class("xattendo-day-pill")
    popup.today_day_pill.set_valign(Gtk.Align.CENTER)
    today_strip.pack_start(popup.today_dot_lbl, False, False, 0)
    today_strip.pack_start(popup.today_date_lbl, True, True, 0)
    today_strip.pack_end(popup.today_day_pill, False, False, 0)
    page.pack_start(today_strip, False, False, 0)

    # Card 1: Today's active time (hover reveals live HMS, remaining left, Done at HH:MM)
    today_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

    t_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    popup.hero_title_lbl = Gtk.Label(xalign=0)
    popup.hero_title_lbl.get_style_context().add_class("xattendo-panel-label")
    popup.today_right_lbl = Gtk.Label(label="0%", xalign=1)
    popup.today_right_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.today_right_lbl.get_style_context().add_class("xattendo-pct-pill")
    t_top.pack_start(popup.hero_title_lbl, True, True, 0)
    t_top.pack_end(popup.today_right_lbl, False, False, 0)
    today_card.pack_start(t_top, False, False, 0)

    popup.daily_progress = HoverProgressBar()
    popup._bind_hover_source(popup.daily_progress)
    today_card.pack_start(popup.daily_progress, False, False, 0)

    t_foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    t_foot.get_style_context().add_class("xattendo-card-bottom-row")
    popup.today_bottom_lbl = Gtk.Label(label="0m", xalign=0)
    popup.today_bottom_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.today_bottom_lbl.get_style_context().add_class("xattendo-card-primary-val")
    popup.today_hover_badge = Gtk.Label(label="", xalign=1)
    popup.today_hover_badge.set_direction(Gtk.TextDirection.LTR)
    popup.today_hover_badge.set_no_show_all(True)
    popup.today_hover_badge.set_valign(Gtk.Align.CENTER)

    popup.today_locked_badge = Gtk.Box(
        orientation=Gtk.Orientation.HORIZONTAL, spacing=5
    )
    popup.today_locked_badge.get_style_context().add_class("xattendo-locked-pill")
    popup.today_locked_badge.set_direction(Gtk.TextDirection.LTR)
    popup.today_locked_badge.set_no_show_all(True)
    popup.today_locked_badge.set_valign(Gtk.Align.CENTER)
    popup.today_locked_icon = HeaderIcon("lock", size=11)
    popup.today_locked_lbl = Gtk.Label(label="", xalign=0)
    popup.today_locked_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.today_locked_lbl.get_style_context().add_class("xattendo-locked-pill-text")
    popup.today_locked_badge.pack_start(popup.today_locked_icon, False, False, 0)
    popup.today_locked_badge.pack_start(popup.today_locked_lbl, False, False, 0)

    t_foot.pack_start(popup.today_bottom_lbl, True, True, 0)
    t_foot.pack_end(popup.today_hover_badge, False, False, 0)
    t_foot.pack_end(popup.today_locked_badge, False, False, 0)
    today_card.pack_start(t_foot, False, False, 0)

    page.pack_start(popup._wrap_hover_card("today", today_card), False, False, 0)

    # Card 2: Attendo period (hover reveals days left, hours left, ~Xh Ym / day)
    period_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

    p_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    popup.period_range_lbl = Gtk.Label(xalign=0)
    popup.period_range_lbl.get_style_context().add_class("xattendo-panel-label")
    popup.period_right_lbl = Gtk.Label(label="0%", xalign=1)
    popup.period_right_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.period_right_lbl.get_style_context().add_class("xattendo-pct-pill")
    p_top.pack_start(popup.period_range_lbl, True, True, 0)
    p_top.pack_end(popup.period_right_lbl, False, False, 0)
    period_card.pack_start(p_top, False, False, 0)

    popup.period_progress = HoverProgressBar()
    popup._bind_hover_source(popup.period_progress)
    period_card.pack_start(popup.period_progress, False, False, 0)

    p_foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    p_foot.get_style_context().add_class("xattendo-card-bottom-row")
    popup.period_bottom_lbl = Gtk.Label(label="0m of 30h", xalign=0)
    popup.period_bottom_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.period_bottom_lbl.get_style_context().add_class("xattendo-card-primary-val")
    popup.period_hover_badge = Gtk.Label(label="", xalign=1)
    popup.period_hover_badge.set_direction(Gtk.TextDirection.LTR)
    popup.period_hover_badge.set_no_show_all(True)
    popup.period_hover_badge.set_valign(Gtk.Align.CENTER)
    p_foot.pack_start(popup.period_bottom_lbl, True, True, 0)
    p_foot.pack_end(popup.period_hover_badge, False, False, 0)
    period_card.pack_start(p_foot, False, False, 0)

    page.pack_start(popup._wrap_hover_card("period", period_card), False, False, 0)

    # Card 3: 1337 Attendo · this week (hover reveals weekday initials & days to go)
    attendo_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

    a_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    popup.attendo_title_lbl = Gtk.Label(xalign=0)
    popup.attendo_title_lbl.get_style_context().add_class("xattendo-panel-label")
    popup.attendo_days_lbl = Gtk.Label(label="", xalign=1)
    popup.attendo_days_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.attendo_days_lbl.get_style_context().add_class("xattendo-card-meta")
    popup.attendo_link_btn = Gtk.Button(label="Link ↗")
    popup.attendo_link_btn.get_style_context().add_class("xattendo-link-btn")
    popup.attendo_link_btn.set_no_show_all(True)
    popup.attendo_link_btn.connect(
        "clicked", lambda *_: popup._open_link("attendo", ATTENDO_LOGIN_URL)
    )
    popup._bind_hover_source(popup.attendo_link_btn)
    a_top.pack_start(popup.attendo_title_lbl, True, True, 0)
    a_top.pack_end(popup.attendo_link_btn, False, False, 0)
    a_top.pack_end(popup.attendo_days_lbl, False, False, 0)
    attendo_card.pack_start(a_top, False, False, 0)

    popup.attendo_val_lbl = Gtk.Label(label="—", xalign=0)
    popup.attendo_val_lbl.set_direction(Gtk.TextDirection.LTR)
    popup.attendo_val_lbl.get_style_context().add_class("xattendo-big-metric")
    attendo_card.pack_start(popup.attendo_val_lbl, False, False, 0)

    popup.days_bar = CountedDaysBar(show_labels=False)
    popup._bind_hover_source(popup.days_bar)
    attendo_card.pack_start(popup.days_bar, False, False, 0)

    page.pack_start(popup._wrap_hover_card("attendo", attendo_card), False, False, 0)

    return page


def build_update_page(popup) -> Gtk.Widget:
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
    card.get_style_context().add_class("xattendo-update-card")

    icon = HeaderIcon("update", size=28)
    icon.set_halign(Gtk.Align.CENTER)
    icon.get_style_context().add_class("xattendo-stat-cyan")
    card.pack_start(icon, False, False, 2)

    popup.update_req_title_lbl = Gtk.Label()
    popup.update_req_title_lbl.set_halign(Gtk.Align.CENTER)
    popup.update_req_title_lbl.get_style_context().add_class("xattendo-title")
    card.pack_start(popup.update_req_title_lbl, False, False, 0)

    popup.update_req_ver_pill = Gtk.Label(label=f"v{__version__}")
    popup.update_req_ver_pill.set_direction(Gtk.TextDirection.LTR)
    popup.update_req_ver_pill.set_halign(Gtk.Align.CENTER)
    popup.update_req_ver_pill.get_style_context().add_class(
        "xattendo-update-version-pill"
    )
    card.pack_start(popup.update_req_ver_pill, False, False, 0)

    popup.update_req_desc_lbl = Gtk.Label()
    popup.update_req_desc_lbl.set_line_wrap(True)
    popup.update_req_desc_lbl.set_max_width_chars(38)
    popup.update_req_desc_lbl.set_justify(Gtk.Justification.CENTER)
    popup.update_req_desc_lbl.get_style_context().add_class("xattendo-hint")
    card.pack_start(popup.update_req_desc_lbl, False, False, 0)

    popup.update_notes_lbl = Gtk.Label(xalign=0)
    popup.update_notes_lbl.set_line_wrap(True)
    popup.update_notes_lbl.set_max_width_chars(38)
    popup.update_notes_lbl.set_no_show_all(True)
    popup.update_notes_lbl.get_style_context().add_class("xattendo-update-notes")
    card.pack_start(popup.update_notes_lbl, False, False, 0)

    popup.update_err_lbl = Gtk.Label()
    popup.update_err_lbl.set_line_wrap(True)
    popup.update_err_lbl.set_max_width_chars(38)
    popup.update_err_lbl.set_justify(Gtk.Justification.CENTER)
    popup.update_err_lbl.set_no_show_all(True)
    popup.update_err_lbl.get_style_context().add_class("xattendo-update-error")
    card.pack_start(popup.update_err_lbl, False, False, 0)

    popup.force_update_btn = Gtk.Button()
    popup.force_update_btn.get_style_context().add_class("xattendo-btn-primary")
    popup.force_update_btn.connect("clicked", lambda *_: popup._start_update())
    card.pack_start(popup.force_update_btn, False, False, 4)

    page.pack_start(card, True, True, 0)
    return page
