"""General tab Language and Display sections for SettingsPanel."""

from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.constants import (
    DEFAULT_ALMOST_GOAL_MINUTES,
    DEFAULT_REFRESH_INTERVAL,
)
from xattendo_widget.i18n import normalize_lang, tr
from xattendo_widget.models import VALID_PILL_MODES
from xattendo_widget.ui.settings.controls import make_divider
from xattendo_widget.ui.settings.general_accounts import build_accounts_section


SYNC_INTERVAL_OPTIONS = (30, 60, 120, 300, 600)


def build_general_tab(panel) -> Gtk.Widget:
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    page.set_border_width(14)
    page.pack_start(build_accounts_section(panel), False, False, 0)
    page.pack_start(
        build_language_section(
            panel,
        ),
        False,
        False,
        0,
    )
    page.pack_start(
        build_display_section(
            panel,
        ),
        False,
        False,
        0,
    )
    return page


def build_language_section(panel) -> Gtk.Widget:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.get_style_context().add_class("xattendo-section")

    panel.lang_sec_title = Gtk.Label(xalign=0)
    panel.lang_sec_title.get_style_context().add_class("xattendo-section-title")
    box.pack_start(panel.lang_sec_title, False, False, 0)

    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.lang_field_lbl = Gtk.Label(xalign=0)
    panel.lang_field_lbl.get_style_context().add_class("xattendo-field-label")
    row.pack_start(panel.lang_field_lbl, True, True, 0)

    panel.lang_seg_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    panel.lang_seg_box.set_homogeneous(True)
    panel.lang_seg_box.get_style_context().add_class("xattendo-segmented")
    for code, title in (("en", "English"), ("fr", "Français"), ("ar", "العربية")):
        btn = Gtk.Button(label=title)
        btn.get_style_context().add_class("xattendo-seg-btn")
        btn.connect("clicked", lambda _b, c=code: on_language_selected(panel, c))
        panel.lang_seg_box.pack_start(btn, True, True, 0)
        panel._lang_buttons[code] = btn
    row.pack_end(panel.lang_seg_box, False, False, 0)
    box.pack_start(row, False, False, 0)
    return box


def build_display_section(panel) -> Gtk.Widget:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
    box.get_style_context().add_class("xattendo-section")

    panel.topbar_sec_title = Gtk.Label(xalign=0)
    panel.topbar_sec_title.get_style_context().add_class("xattendo-section-title")
    box.pack_start(panel.topbar_sec_title, False, False, 0)

    mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.topbar_mode_lbl = Gtk.Label(xalign=0)
    panel.topbar_mode_lbl.get_style_context().add_class("xattendo-field-label")
    panel.top_bar_switch = Gtk.Switch()
    panel.top_bar_switch.connect(
        "notify::active", lambda sw, *_: panel.preset_row.set_sensitive(sw.get_active())
    )
    mode_row.pack_start(panel.topbar_mode_lbl, True, True, 0)
    mode_row.pack_end(panel.top_bar_switch, False, False, 0)
    box.pack_start(mode_row, False, False, 0)

    pin_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.pin_pos_lbl = Gtk.Label(xalign=0)
    panel.pin_pos_lbl.get_style_context().add_class("xattendo-field-label")
    panel.pin_switch = Gtk.Switch()
    pin_row.pack_start(panel.pin_pos_lbl, True, True, 0)
    pin_row.pack_end(panel.pin_switch, False, False, 0)
    box.pack_start(pin_row, False, False, 0)

    eta_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.show_pill_eta_lbl = Gtk.Label(xalign=0)
    panel.show_pill_eta_lbl.get_style_context().add_class("xattendo-field-label")
    panel.show_pill_eta_switch = Gtk.Switch()
    eta_row.pack_start(panel.show_pill_eta_lbl, True, True, 0)
    eta_row.pack_end(panel.show_pill_eta_switch, False, False, 0)
    box.pack_start(eta_row, False, False, 0)

    locked_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.show_locked_time_lbl = Gtk.Label(xalign=0)
    panel.show_locked_time_lbl.get_style_context().add_class("xattendo-field-label")
    panel.show_locked_time_switch = Gtk.Switch()
    locked_row.pack_start(panel.show_locked_time_lbl, True, True, 0)
    locked_row.pack_end(panel.show_locked_time_switch, False, False, 0)
    box.pack_start(locked_row, False, False, 0)

    notif_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.notif_lbl = Gtk.Label(xalign=0)
    panel.notif_lbl.get_style_context().add_class("xattendo-field-label")
    panel.notif_switch = Gtk.Switch()
    panel.notif_switch.connect(
        "notify::active", lambda sw, *_: panel._sync_notif_sensitivity()
    )
    notif_row.pack_start(panel.notif_lbl, True, True, 0)
    notif_row.pack_end(panel.notif_switch, False, False, 0)
    box.pack_start(notif_row, False, False, 0)

    # Disclosure: Advanced (Bar position, Pill display, Notification details)
    adv_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

    pos_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.bar_pos_lbl = Gtk.Label(xalign=0)
    panel.bar_pos_lbl.get_style_context().add_class("xattendo-field-label")
    pos_row.pack_start(panel.bar_pos_lbl, True, True, 0)
    panel.preset_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    panel.preset_row.set_homogeneous(True)
    panel.preset_row.get_style_context().add_class("xattendo-segmented")
    for preset in ("left", "center_right", "right"):
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-seg-btn")
        btn.connect("clicked", lambda _b, p=preset: on_preset_clicked(panel, p))
        panel.preset_row.pack_start(btn, True, True, 0)
        panel._preset_buttons[preset] = btn
    pos_row.pack_end(panel.preset_row, False, False, 0)
    adv_body.pack_start(pos_row, False, False, 0)

    disp_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.pill_mode_lbl = Gtk.Label(xalign=0)
    panel.pill_mode_lbl.get_style_context().add_class("xattendo-field-label")
    disp_row.pack_start(panel.pill_mode_lbl, True, True, 0)
    panel.pill_mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    panel.pill_mode_row.set_homogeneous(True)
    panel.pill_mode_row.get_style_context().add_class("xattendo-segmented")
    for mode in VALID_PILL_MODES:
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-seg-btn")
        btn.connect("clicked", lambda _b, m=mode: select_pill_mode(panel, m))
        panel.pill_mode_row.pack_start(btn, True, True, 0)
        panel._mode_buttons[mode] = btn
    disp_row.pack_end(panel.pill_mode_row, False, False, 0)
    adv_body.pack_start(disp_row, False, False, 0)

    adv_body.pack_start(make_divider(), False, False, 0)

    panel.notif_details_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    goal_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.goal_notify_lbl = Gtk.Label(xalign=0)
    panel.goal_notify_lbl.get_style_context().add_class("xattendo-field-label")
    panel.goal_notify_switch = Gtk.Switch()
    goal_row.pack_start(panel.goal_notify_lbl, True, True, 0)
    goal_row.pack_end(panel.goal_notify_switch, False, False, 0)
    panel.notif_details_box.pack_start(goal_row, False, False, 0)

    almost_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.almost_lbl = Gtk.Label(xalign=0)
    panel.almost_lbl.get_style_context().add_class("xattendo-field-label")
    panel.almost_switch = Gtk.Switch()
    panel.almost_switch.connect(
        "notify::active",
        lambda sw, *_: panel.almost_spin.set_sensitive(sw.get_active()),
    )
    almost_row.pack_start(panel.almost_lbl, True, True, 0)
    almost_row.pack_end(panel.almost_switch, False, False, 0)
    panel.notif_details_box.pack_start(almost_row, False, False, 0)

    min_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.almost_min_lbl = Gtk.Label(xalign=0)
    panel.almost_min_lbl.get_style_context().add_class("xattendo-hint")
    adj = Gtk.Adjustment(
        value=DEFAULT_ALMOST_GOAL_MINUTES,
        lower=5,
        upper=120,
        step_increment=5,
        page_increment=15,
    )
    panel.almost_spin = Gtk.SpinButton(adjustment=adj, numeric=True)
    panel.almost_spin.set_width_chars(3)
    panel.min_unit_lbl = Gtk.Label(xalign=0)
    panel.min_unit_lbl.get_style_context().add_class("xattendo-hint")
    min_row.pack_start(panel.almost_min_lbl, True, True, 0)
    min_row.pack_end(panel.min_unit_lbl, False, False, 2)
    min_row.pack_end(panel.almost_spin, False, False, 4)
    panel.notif_details_box.pack_start(min_row, False, False, 0)

    adv_body.pack_start(panel.notif_details_box, False, False, 0)

    (
        display_adv_wrap,
        panel.display_adv_btn,
        panel.display_adv_title_lbl,
        panel.display_adv_summary_lbl,
        panel.display_adv_chev_lbl,
        panel.display_adv_revealer,
    ) = panel._build_disclosure_row(adv_body)
    box.pack_start(display_adv_wrap, False, False, 0)
    return box


def on_language_selected(panel, lang: str) -> None:
    norm = normalize_lang(lang)
    if panel.config_service.config.language == norm:
        return
    panel.config_service.config.language = norm
    panel.config_service.save(notify=True)
    panel.apply_language(norm)


def select_pill_mode(panel, mode: str) -> None:
    panel._draft_mode = mode
    panel._style_segmented_buttons(panel._mode_buttons, mode)


def on_preset_clicked(panel, preset: str) -> None:
    panel._style_segmented_buttons(panel._preset_buttons, preset)
    if panel.on_top_bar_preset:
        panel.on_top_bar_preset(preset)


def select_period_start_day(panel, weekday: Optional[int]) -> None:
    panel._draft_period_start_weekday = weekday
    for wd, btn in panel._period_day_buttons.items():
        ctx = btn.get_style_context()
        ctx.remove_class("xattendo-btn")
        ctx.remove_class("xattendo-btn-primary")
        ctx.add_class("xattendo-btn-primary" if wd == weekday else "xattendo-btn")


def repopulate_refresh_combo(
    panel, lang: str, selected_id: Optional[str] = None
) -> None:
    prev_id = (
        selected_id
        or panel.refresh_combo.get_active_id()
        or str(DEFAULT_REFRESH_INTERVAL)
    )
    panel.refresh_combo.remove_all()
    for sec in SYNC_INTERVAL_OPTIONS:
        panel.refresh_combo.append(str(sec), tr(lang, f"sync_opt_{sec}"))
    if not panel.refresh_combo.set_active_id(prev_id):
        panel.refresh_combo.set_active_id(str(DEFAULT_REFRESH_INTERVAL))
    panel._refresh_acc_sync_summary()
