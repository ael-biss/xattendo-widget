"""Alerts tab builder, idle flash timing, and sound controls for SettingsPanel."""

from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.constants import (
    DEFAULT_IDLE_FLASH_SECONDS,
    DEFAULT_SOUND_PRESET,
    DEFAULT_SOUND_VOLUME,
    MAX_IDLE_FLASH_SECONDS,
    MAX_SOUND_VOLUME,
    MIN_IDLE_FLASH_SECONDS,
    MIN_SOUND_VOLUME,
    VALID_SOUND_PRESETS,
)
from xattendo_widget.i18n import tr
from xattendo_widget.ui.settings.alerts_overlay import build_overlay_card
from xattendo_widget.ui.settings.controls import make_divider


def build_alerts_tab(panel) -> Gtk.Widget:
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    page.set_border_width(14)

    # PRE-LOCK IDLE FLASH card
    flash_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    flash_card.get_style_context().add_class("xattendo-section")

    panel.prelock_sec_lbl = Gtk.Label(xalign=0)
    panel.prelock_sec_lbl.get_style_context().add_class("xattendo-section-title")
    flash_card.pack_start(panel.prelock_sec_lbl, False, False, 0)

    flash_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.idle_flash_lbl = Gtk.Label(xalign=0)
    panel.idle_flash_lbl.get_style_context().add_class("xattendo-field-label")
    panel.idle_flash_switch = Gtk.Switch()
    panel.idle_flash_switch.connect("notify::active", panel._on_idle_flash_toggled)
    flash_row.pack_start(panel.idle_flash_lbl, True, True, 0)
    flash_row.pack_end(panel.idle_flash_switch, False, False, 0)
    flash_card.pack_start(flash_row, False, False, 0)

    panel.idle_flash_off_hint_lbl = Gtk.Label(xalign=0)
    panel.idle_flash_off_hint_lbl.set_line_wrap(True)
    panel.idle_flash_off_hint_lbl.set_max_width_chars(46)
    panel.idle_flash_off_hint_lbl.set_no_show_all(True)
    panel.idle_flash_off_hint_lbl.get_style_context().add_class("xattendo-hint")
    flash_card.pack_start(panel.idle_flash_off_hint_lbl, False, False, 0)

    # Master toggle revealer for Pre-Lock Idle Flash
    idle_time_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.idle_after_lbl = Gtk.Label(xalign=0)
    panel.idle_after_lbl.get_style_context().add_class("xattendo-field-label")
    idle_time_row.pack_start(panel.idle_after_lbl, True, True, 0)

    panel.idle_time_inputs_box = Gtk.Box(
        orientation=Gtk.Orientation.HORIZONTAL, spacing=4
    )
    max_idle_min = MAX_IDLE_FLASH_SECONDS // 60
    min_adj = Gtk.Adjustment(
        value=DEFAULT_IDLE_FLASH_SECONDS // 60,
        lower=0,
        upper=max_idle_min,
        step_increment=1,
        page_increment=1,
    )
    panel.idle_min_spin = Gtk.SpinButton(adjustment=min_adj, numeric=True)
    panel.idle_min_spin.set_width_chars(2)
    panel.idle_min_spin.connect("value-changed", panel._on_idle_time_changed)
    panel.idle_min_unit_lbl = Gtk.Label(xalign=0)
    panel.idle_min_unit_lbl.get_style_context().add_class("xattendo-hint")

    sec_adj = Gtk.Adjustment(
        value=DEFAULT_IDLE_FLASH_SECONDS % 60,
        lower=0,
        upper=59,
        step_increment=5,
        page_increment=15,
    )
    panel.idle_sec_spin = Gtk.SpinButton(adjustment=sec_adj, numeric=True)
    panel.idle_sec_spin.set_width_chars(2)
    panel.idle_sec_spin.connect("value-changed", panel._on_idle_time_changed)
    panel.idle_sec_unit_lbl = Gtk.Label(xalign=0)
    panel.idle_sec_unit_lbl.get_style_context().add_class("xattendo-hint")

    panel.idle_time_inputs_box.pack_start(panel.idle_min_spin, False, False, 0)
    panel.idle_time_inputs_box.pack_start(panel.idle_min_unit_lbl, False, False, 2)
    panel.idle_time_inputs_box.pack_start(panel.idle_sec_spin, False, False, 2)
    panel.idle_time_inputs_box.pack_start(panel.idle_sec_unit_lbl, False, False, 0)
    idle_time_row.pack_end(panel.idle_time_inputs_box, False, False, 0)

    (
        idle_trig_wrap,
        panel.idle_trigger_btn,
        panel.idle_trigger_title_lbl,
        panel.idle_trigger_summary_lbl,
        panel.idle_trigger_chev_lbl,
        panel.idle_trigger_revealer,
    ) = panel._build_disclosure_row(idle_time_row)

    panel.idle_flash_revealer = Gtk.Revealer()
    panel.idle_flash_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
    panel.idle_flash_revealer.set_transition_duration(160)
    panel.idle_flash_revealer.set_reveal_child(False)
    panel.idle_flash_revealer.add(idle_trig_wrap)
    flash_card.pack_start(panel.idle_flash_revealer, False, False, 0)
    page.pack_start(flash_card, False, False, 0)

    build_overlay_card(panel)

    # Dependent cards container (revealed only when Flash before auto-lock is ON)
    dependents_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    dependents_box.pack_start(panel.overlay_card, False, False, 0)

    # SOUND card (pre-lock alert sound, disabled by default)
    panel.sound_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    panel.sound_card.get_style_context().add_class("xattendo-section")

    s_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.sound_sec_lbl = Gtk.Label(xalign=0)
    panel.sound_sec_lbl.get_style_context().add_class("xattendo-section-title")
    panel.sound_status_lbl = Gtk.Label(xalign=1)
    panel.sound_status_lbl.get_style_context().add_class("xattendo-hint")
    s_hdr.pack_start(panel.sound_sec_lbl, True, True, 0)
    s_hdr.pack_end(panel.sound_status_lbl, False, False, 0)
    panel.sound_card.pack_start(s_hdr, False, False, 0)

    sound_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.sound_lbl = Gtk.Label(xalign=0)
    panel.sound_lbl.get_style_context().add_class("xattendo-field-label")
    panel.sound_switch = Gtk.Switch()
    panel.sound_switch.connect("notify::active", panel._on_sound_toggled)
    sound_row.pack_start(panel.sound_lbl, True, True, 0)
    sound_row.pack_end(panel.sound_switch, False, False, 0)
    panel.sound_card.pack_start(sound_row, False, False, 0)

    panel.sound_hint_lbl = Gtk.Label(xalign=0)
    panel.sound_hint_lbl.set_no_show_all(True)
    panel.sound_hint_lbl.get_style_context().add_class("xattendo-hint")
    panel.sound_card.pack_start(panel.sound_hint_lbl, False, False, 0)

    panel.sound_controls_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    preset_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.sound_preset_lbl = Gtk.Label(xalign=0)
    panel.sound_preset_lbl.get_style_context().add_class("xattendo-hint")
    preset_row.pack_start(panel.sound_preset_lbl, True, True, 0)

    panel.sound_preset_combo = Gtk.ComboBoxText()
    panel.sound_preset_combo.connect("changed", panel._on_sound_preset_changed)
    panel.sound_test_btn = Gtk.Button()
    panel.sound_test_btn.get_style_context().add_class("xattendo-btn")
    panel.sound_test_btn.connect("clicked", panel._on_test_sound_clicked)
    preset_row.pack_end(panel.sound_test_btn, False, False, 0)
    preset_row.pack_end(panel.sound_preset_combo, False, False, 4)
    panel.sound_controls_box.pack_start(preset_row, False, False, 0)

    vol_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.sound_vol_lbl = Gtk.Label(xalign=0)
    panel.sound_vol_lbl.get_style_context().add_class("xattendo-hint")
    panel.sound_volume_val_lbl = Gtk.Label(label="50%", xalign=1)
    panel.sound_volume_val_lbl.get_style_context().add_class("xattendo-mono-sm")
    vol_hdr.pack_start(panel.sound_vol_lbl, True, True, 0)
    vol_hdr.pack_end(panel.sound_volume_val_lbl, False, False, 0)
    panel.sound_controls_box.pack_start(vol_hdr, False, False, 0)

    vol_adj = Gtk.Adjustment(
        value=DEFAULT_SOUND_VOLUME,
        lower=MIN_SOUND_VOLUME,
        upper=MAX_SOUND_VOLUME,
        step_increment=5,
        page_increment=10,
    )
    panel.sound_volume_scale = Gtk.Scale(
        orientation=Gtk.Orientation.HORIZONTAL, adjustment=vol_adj
    )
    panel.sound_volume_scale.set_digits(0)
    panel.sound_volume_scale.set_draw_value(False)
    panel.sound_volume_scale.set_hexpand(True)
    panel.sound_volume_scale.connect("value-changed", panel._on_sound_volume_changed)
    panel.sound_controls_box.pack_start(panel.sound_volume_scale, False, False, 0)

    panel.sound_controls_revealer = Gtk.Revealer()
    panel.sound_controls_revealer.set_transition_type(
        Gtk.RevealerTransitionType.SLIDE_DOWN
    )
    panel.sound_controls_revealer.set_transition_duration(160)
    panel.sound_controls_revealer.set_reveal_child(False)
    panel.sound_controls_revealer.add(panel.sound_controls_box)

    panel.sound_card.pack_start(panel.sound_controls_revealer, False, False, 0)
    dependents_box.pack_start(panel.sound_card, False, False, 0)

    panel.alerts_dependents_revealer = Gtk.Revealer()
    panel.alerts_dependents_revealer.set_transition_type(
        Gtk.RevealerTransitionType.SLIDE_DOWN
    )
    panel.alerts_dependents_revealer.set_transition_duration(160)
    panel.alerts_dependents_revealer.set_reveal_child(False)
    panel.alerts_dependents_revealer.add(dependents_box)
    page.pack_start(panel.alerts_dependents_revealer, False, False, 0)
    return page


def sync_notif_sensitivity(panel) -> None:
    active = panel.notif_switch.get_active()
    panel.notif_details_box.set_sensitive(active)


def refresh_trigger_summary(panel) -> None:
    lang = panel._lang()
    mins = int(panel.idle_min_spin.get_value())
    secs = int(panel.idle_sec_spin.get_value())
    if mins > 0 and secs > 0:
        txt = tr(lang, "trigger_time_summary", m=mins, s=secs)
    elif mins > 0:
        txt = tr(lang, "trigger_time_summary_m_only", m=mins)
    else:
        txt = tr(lang, "trigger_time_summary_s_only", s=secs)
    panel.idle_trigger_summary_lbl.set_text(txt)


def on_idle_time_changed(panel, _spin: Gtk.SpinButton) -> None:
    if panel._syncing_idle_time:
        return
    panel._syncing_idle_time = True
    try:
        max_min = MAX_IDLE_FLASH_SECONDS // 60
        mins = int(panel.idle_min_spin.get_value())
        sec_adj = panel.idle_sec_spin.get_adjustment()
        if mins >= max_min:
            panel.idle_min_spin.set_value(max_min)
            sec_adj.set_upper(0)
            panel.idle_sec_spin.set_value(0)
        else:
            sec_adj.set_upper(59)
            if (
                mins == 0
                and int(panel.idle_sec_spin.get_value()) < MIN_IDLE_FLASH_SECONDS
            ):
                panel.idle_sec_spin.set_value(MIN_IDLE_FLASH_SECONDS)
    finally:
        panel._syncing_idle_time = False
        refresh_trigger_summary(
            panel,
        )


def refresh_idle_flash_ui(panel, active: bool) -> None:
    panel.idle_flash_revealer.set_reveal_child(active)
    panel.alerts_dependents_revealer.set_reveal_child(active)
    panel.overlay_card.set_sensitive(active)
    panel.sound_card.set_sensitive(active)
    if active:
        panel.idle_flash_off_hint_lbl.hide()
    else:
        panel.idle_flash_off_hint_lbl.show()


def on_idle_flash_toggled(panel, sw: Gtk.Switch, _pspec) -> None:
    refresh_idle_flash_ui(panel, sw.get_active())


def on_sound_toggled(panel, sw: Gtk.Switch, _pspec) -> None:
    active = sw.get_active()
    panel.sound_controls_revealer.set_reveal_child(active)
    refresh_sound_status_ui(panel, active)


def refresh_sound_status_ui(panel, active: bool) -> None:
    lang = panel._lang()
    ctx = panel.sound_status_lbl.get_style_context()
    if active:
        ctx.remove_class("xattendo-hint")
        ctx.add_class("xattendo-badge-on")
        panel.sound_status_lbl.set_text(tr(lang, "sound_on_badge"))
        panel.sound_hint_lbl.hide()
    else:
        ctx.remove_class("xattendo-badge-on")
        ctx.add_class("xattendo-hint")
        panel.sound_status_lbl.set_text(tr(lang, "off_by_default_badge"))
        panel.sound_hint_lbl.show()


def on_sound_preset_changed(panel, combo: Gtk.ComboBoxText) -> None:
    active = combo.get_active_id()
    if active in VALID_SOUND_PRESETS:
        panel._draft_sound_preset = active


def on_sound_volume_changed(panel, scale: Gtk.Scale) -> None:
    vol = int(round(scale.get_value()))
    panel.sound_volume_val_lbl.set_text(f"{vol}%")


def on_test_sound_clicked(panel, _btn: Gtk.Button) -> None:
    if panel.on_test_sound:
        vol = max(
            MIN_SOUND_VOLUME,
            min(MAX_SOUND_VOLUME, int(round(panel.sound_volume_scale.get_value()))),
        )
        panel.on_test_sound(vol, panel._draft_sound_preset)


def repopulate_sound_combo(panel, lang: str, selected_id: Optional[str] = None) -> None:
    prev_id = selected_id or panel._draft_sound_preset or DEFAULT_SOUND_PRESET
    panel.sound_preset_combo.remove_all()
    for preset in VALID_SOUND_PRESETS:
        panel.sound_preset_combo.append(preset, tr(lang, f"sound_preset_{preset}"))
    if not panel.sound_preset_combo.set_active_id(prev_id):
        panel.sound_preset_combo.set_active_id(DEFAULT_SOUND_PRESET)
