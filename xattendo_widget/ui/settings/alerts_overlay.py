"""Screen overlay appearance, size, position, and preview controls for Alerts tab."""

import math
from typing import Optional

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_COLOR,
    DEFAULT_IDLE_OVERLAY_OPACITY,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    IDLE_OVERLAY_PRESET_COLORS,
    MAX_IDLE_OVERLAY_OPACITY,
    MAX_IDLE_OVERLAY_SIZE_PCT,
    MIN_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_SIZE_PCT,
    OVERLAY_POSITION_PRESETS,
    OVERLAY_SIZE_PRESETS,
)
from xattendo_widget.i18n import tr
from xattendo_widget.models import normalize_hex_color, parse_hex_color
from xattendo_widget.ui.ring_widget import OverlaySizePreview
from xattendo_widget.ui.settings.controls import make_divider


def build_overlay_card(panel) -> Gtk.Box:
    # SCREEN OVERLAY card
    panel.overlay_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    panel.overlay_card.get_style_context().add_class("xattendo-section")

    panel.overlay_sec_lbl = Gtk.Label(xalign=0)
    panel.overlay_sec_lbl.get_style_context().add_class("xattendo-section-title")
    panel.overlay_card.pack_start(panel.overlay_sec_lbl, False, False, 0)

    ov_toggle_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.idle_overlay_lbl = Gtk.Label(xalign=0)
    panel.idle_overlay_lbl.get_style_context().add_class("xattendo-field-label")
    panel.idle_overlay_switch = Gtk.Switch()
    panel.idle_overlay_switch.connect(
        "notify::active",
        lambda sw, *_: panel.overlay_controls_revealer.set_reveal_child(
            sw.get_active()
        ),
    )
    ov_toggle_row.pack_start(panel.idle_overlay_lbl, True, True, 0)
    ov_toggle_row.pack_end(panel.idle_overlay_switch, False, False, 0)
    panel.overlay_card.pack_start(ov_toggle_row, False, False, 0)

    panel.idle_overlay_style_box = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL, spacing=8
    )

    # Size presets row
    size_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.idle_size_lbl = Gtk.Label(xalign=0)
    panel.idle_size_lbl.get_style_context().add_class("xattendo-hint")
    size_row.pack_start(panel.idle_size_lbl, True, True, 0)

    panel.overlay_size_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    panel.overlay_size_seg.set_homogeneous(True)
    panel.overlay_size_seg.get_style_context().add_class("xattendo-segmented")
    for key, pct in OVERLAY_SIZE_PRESETS:
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-seg-btn")
        btn.connect(
            "clicked", lambda _b, p=pct: panel.idle_overlay_size_scale.set_value(p)
        )
        panel.overlay_size_seg.pack_start(btn, True, True, 0)
        panel._overlay_size_preset_buttons[key] = btn
    size_row.pack_end(panel.overlay_size_seg, False, False, 0)
    panel.idle_overlay_style_box.pack_start(size_row, False, False, 0)

    # Color row (6 circular dots + custom)
    color_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.idle_color_lbl = Gtk.Label(xalign=0)
    panel.idle_color_lbl.get_style_context().add_class("xattendo-hint")
    color_row.pack_start(panel.idle_color_lbl, True, True, 0)

    panel.idle_color_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    for hex_col in IDLE_OVERLAY_PRESET_COLORS:
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-color-circle")
        btn.set_tooltip_text(hex_col)
        btn.add(make_color_dot(hex_col))
        btn.connect("clicked", lambda _b, c=hex_col: select_overlay_color(panel, c))
        panel.idle_color_row.pack_start(btn, False, False, 0)
        panel._overlay_color_buttons[hex_col] = btn

    panel.idle_custom_color_btn = Gtk.Button()
    panel.idle_custom_color_btn.get_style_context().add_class("xattendo-color-swatch")
    custom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    panel._custom_color_dot = make_color_dot(DEFAULT_IDLE_OVERLAY_COLOR)
    panel.idle_custom_color_lbl = Gtk.Label()
    custom_box.pack_start(panel._custom_color_dot, False, False, 0)
    custom_box.pack_start(panel.idle_custom_color_lbl, False, False, 0)
    panel.idle_custom_color_btn.add(custom_box)
    panel.idle_custom_color_btn.connect("clicked", panel._on_custom_color_clicked)
    panel.idle_color_row.pack_start(panel.idle_custom_color_btn, False, False, 0)
    color_row.pack_end(panel.idle_color_row, False, False, 0)
    panel.idle_overlay_style_box.pack_start(color_row, False, False, 0)

    # Disclosure: More options (opacity, custom size, position/preview when <100%, Preview overlay)
    more_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

    opacity_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.idle_opacity_lbl = Gtk.Label(xalign=0)
    panel.idle_opacity_lbl.get_style_context().add_class("xattendo-hint")
    opacity_row.pack_start(panel.idle_opacity_lbl, False, False, 0)

    opacity_adj = Gtk.Adjustment(
        value=round(DEFAULT_IDLE_OVERLAY_OPACITY * 100),
        lower=round(MIN_IDLE_OVERLAY_OPACITY * 100),
        upper=round(MAX_IDLE_OVERLAY_OPACITY * 100),
        step_increment=5,
        page_increment=10,
    )
    panel.idle_opacity_scale = Gtk.Scale(
        orientation=Gtk.Orientation.HORIZONTAL, adjustment=opacity_adj
    )
    panel.idle_opacity_scale.set_digits(0)
    panel.idle_opacity_scale.set_draw_value(False)
    panel.idle_opacity_scale.set_hexpand(True)
    panel.idle_opacity_scale.connect("value-changed", panel._on_opacity_changed)
    opacity_row.pack_start(panel.idle_opacity_scale, True, True, 0)

    panel.idle_opacity_val_lbl = Gtk.Label(label="25%", xalign=1)
    panel.idle_opacity_val_lbl.set_width_chars(4)
    panel.idle_opacity_val_lbl.get_style_context().add_class("xattendo-mono-sm")
    opacity_row.pack_end(panel.idle_opacity_val_lbl, False, False, 0)
    more_body.pack_start(opacity_row, False, False, 0)

    cust_size_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.overlay_custom_lbl = Gtk.Label(xalign=0)
    panel.overlay_custom_lbl.get_style_context().add_class("xattendo-hint")
    cust_size_row.pack_start(panel.overlay_custom_lbl, False, False, 0)

    size_adj = Gtk.Adjustment(
        value=DEFAULT_IDLE_OVERLAY_SIZE_PCT,
        lower=MIN_IDLE_OVERLAY_SIZE_PCT,
        upper=MAX_IDLE_OVERLAY_SIZE_PCT,
        step_increment=5,
        page_increment=10,
    )
    panel.idle_overlay_size_scale = Gtk.Scale(
        orientation=Gtk.Orientation.HORIZONTAL, adjustment=size_adj
    )
    panel.idle_overlay_size_scale.set_digits(0)
    panel.idle_overlay_size_scale.set_draw_value(False)
    panel.idle_overlay_size_scale.set_hexpand(True)
    panel.idle_overlay_size_scale.connect(
        "value-changed", panel._on_overlay_size_changed
    )
    cust_size_row.pack_start(panel.idle_overlay_size_scale, True, True, 0)

    panel.idle_overlay_size_val_lbl = Gtk.Label(label="100%", xalign=1)
    panel.idle_overlay_size_val_lbl.set_width_chars(4)
    panel.idle_overlay_size_val_lbl.get_style_context().add_class("xattendo-mono-sm")
    cust_size_row.pack_end(panel.idle_overlay_size_val_lbl, False, False, 0)
    more_body.pack_start(cust_size_row, False, False, 0)

    # Conditional position & monitor preview (only revealed when custom size < 100%)
    pos_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    preview_split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    preview_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    preview_col.set_valign(Gtk.Align.CENTER)
    panel.overlay_size_preview = OverlaySizePreview(
        width=116,
        height=66,
        on_position_changed=panel._on_overlay_pos_dragged,
    )
    panel.overlay_drag_hint_lbl = Gtk.Label()
    panel.overlay_drag_hint_lbl.get_style_context().add_class("xattendo-hint")
    preview_col.pack_start(panel.overlay_size_preview, False, False, 0)
    preview_col.pack_start(panel.overlay_drag_hint_lbl, False, False, 0)
    preview_split.pack_start(preview_col, False, False, 0)

    panel.overlay_pos_row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    panel.overlay_pos_row.set_valign(Gtk.Align.CENTER)
    panel.overlay_pos_lbl = Gtk.Label(xalign=0)
    panel.overlay_pos_lbl.get_style_context().add_class("xattendo-hint")
    panel.overlay_pos_row.pack_start(panel.overlay_pos_lbl, False, False, 0)

    panel.overlay_pos_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    panel.overlay_pos_seg.get_style_context().add_class("xattendo-segmented")
    pos_labels = {
        "top_left": "↖",
        "top_right": "↗",
        "center": "Center",
        "bottom_left": "↙",
        "bottom_right": "↘",
    }
    for key, px, py in OVERLAY_POSITION_PRESETS:
        btn = Gtk.Button(label=pos_labels[key])
        btn.get_style_context().add_class("xattendo-seg-btn")
        btn.connect(
            "clicked", lambda _b, x=px, y=py: select_overlay_position(panel, x, y)
        )
        panel.overlay_pos_seg.pack_start(btn, False, False, 0)
        panel._overlay_pos_buttons[key] = btn
    panel.overlay_pos_row.pack_start(panel.overlay_pos_seg, False, False, 0)
    preview_split.pack_start(panel.overlay_pos_row, True, True, 0)
    pos_box.pack_start(preview_split, False, False, 0)

    panel.overlay_position_revealer = Gtk.Revealer()
    panel.overlay_position_revealer.set_transition_type(
        Gtk.RevealerTransitionType.SLIDE_DOWN
    )
    panel.overlay_position_revealer.set_transition_duration(160)
    panel.overlay_position_revealer.set_reveal_child(False)
    panel.overlay_position_revealer.add(pos_box)
    more_body.pack_start(panel.overlay_position_revealer, False, False, 0)

    panel.idle_preview_btn = Gtk.Button()
    panel.idle_preview_btn.get_style_context().add_class("xattendo-btn")
    panel.idle_preview_btn.connect("clicked", panel._on_preview_overlay_clicked)
    more_body.pack_start(panel.idle_preview_btn, False, False, 0)

    (
        overlay_more_wrap,
        panel.overlay_more_btn,
        panel.overlay_more_title_lbl,
        panel.overlay_more_summary_lbl,
        panel.overlay_more_chev_lbl,
        panel.overlay_more_revealer,
    ) = panel._build_disclosure_row(more_body)
    panel.idle_overlay_style_box.pack_start(overlay_more_wrap, False, False, 0)

    panel.overlay_controls_revealer = Gtk.Revealer()
    panel.overlay_controls_revealer.set_transition_type(
        Gtk.RevealerTransitionType.SLIDE_DOWN
    )
    panel.overlay_controls_revealer.set_transition_duration(160)
    panel.overlay_controls_revealer.set_reveal_child(False)
    panel.overlay_controls_revealer.add(panel.idle_overlay_style_box)

    panel.overlay_card.pack_start(panel.overlay_controls_revealer, False, False, 0)
    return panel.overlay_card


def refresh_overlay_more_summary(panel) -> None:
    lang = panel._lang()
    pct = int(round(panel.idle_opacity_scale.get_value()))
    panel.overlay_more_summary_lbl.set_text(
        tr(lang, "overlay_more_summary", opacity=pct)
    )


def make_color_dot(hex_color: str) -> Gtk.DrawingArea:
    dot = Gtk.DrawingArea()
    dot.set_size_request(14, 14)
    dot.set_valign(Gtk.Align.CENTER)
    dot._dot_rgb = parse_hex_color(hex_color)  # type: ignore[attr-defined]

    def _draw(widget, ctx: cairo.Context) -> bool:
        w = float(widget.get_allocated_width())
        h = float(widget.get_allocated_height())
        r, g, b = widget._dot_rgb  # type: ignore[attr-defined]
        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        ctx.set_source_rgb(r, g, b)
        ctx.arc(w / 2.0, h / 2.0, min(w, h) / 2.0 - 1.0, 0.0, 2.0 * 3.14159265)
        ctx.fill_preserve()
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.35)
        ctx.set_line_width(1.0)
        ctx.stroke()
        return False

    dot.connect("draw", _draw)
    return dot


def select_overlay_color(panel, hex_color: str) -> None:
    norm = normalize_hex_color(hex_color, DEFAULT_IDLE_OVERLAY_COLOR)
    panel._draft_overlay_color = norm
    for col, btn in panel._overlay_color_buttons.items():
        ctx = btn.get_style_context()
        if col == norm:
            ctx.add_class("active")
        else:
            ctx.remove_class("active")

    is_custom = norm not in panel._overlay_color_buttons
    custom_ctx = panel.idle_custom_color_btn.get_style_context()
    if is_custom:
        custom_ctx.add_class("active")
    else:
        custom_ctx.remove_class("active")
    panel._custom_color_dot._dot_rgb = parse_hex_color(norm)  # type: ignore[attr-defined]
    panel._custom_color_dot.queue_draw()
    refresh_overlay_preview(
        panel,
    )


def on_custom_color_clicked(panel, _btn: Gtk.Button) -> None:
    dialog = Gtk.ColorChooserDialog(
        title=tr(panel._lang(), "idle_color_dialog_title"),
        parent=panel._get_parent_window(),
    )
    dialog.set_use_alpha(False)
    rgba = Gdk.RGBA()
    rgba.parse(panel._draft_overlay_color)
    dialog.set_rgba(rgba)
    panel._color_dialog_open = True
    try:
        if dialog.run() == Gtk.ResponseType.OK:
            chosen = dialog.get_rgba()
            hex_col = "#{:02x}{:02x}{:02x}".format(
                max(0, min(255, int(round(chosen.red * 255)))),
                max(0, min(255, int(round(chosen.green * 255)))),
                max(0, min(255, int(round(chosen.blue * 255)))),
            )
            select_overlay_color(panel, hex_col)
    finally:
        dialog.destroy()
        panel._color_dialog_open = False


def on_opacity_changed(panel, scale: Gtk.Scale) -> None:
    pct = int(round(scale.get_value()))
    panel.idle_opacity_val_lbl.set_text(f"{pct}%")
    refresh_overlay_more_summary(
        panel,
    )
    refresh_overlay_preview(
        panel,
    )


def on_overlay_size_changed(panel, _scale: Gtk.Scale) -> None:
    pct = int(round(panel.idle_overlay_size_scale.get_value()))
    if pct >= MAX_IDLE_OVERLAY_SIZE_PCT:
        panel.idle_overlay_size_val_lbl.set_text(
            tr(panel._lang(), "idle_overlay_size_full")
        )
    else:
        panel.idle_overlay_size_val_lbl.set_text(f"{pct}%")
    matched_key = next((k for k, p in OVERLAY_SIZE_PRESETS if p == pct), None)
    panel._style_segmented_buttons(panel._overlay_size_preset_buttons, matched_key)
    is_partial = pct < MAX_IDLE_OVERLAY_SIZE_PCT
    panel.overlay_position_revealer.set_reveal_child(is_partial)
    panel.overlay_pos_row.set_sensitive(is_partial)
    panel.overlay_drag_hint_lbl.set_sensitive(is_partial)
    refresh_overlay_preview(
        panel,
    )


def select_overlay_position(panel, pos_x: float, pos_y: float) -> None:
    panel._draft_overlay_pos_x = max(0.0, min(1.0, float(pos_x)))
    panel._draft_overlay_pos_y = max(0.0, min(1.0, float(pos_y)))
    refresh_overlay_pos_buttons(
        panel,
    )
    refresh_overlay_preview(
        panel,
    )


def on_overlay_pos_dragged(panel, pos_x: float, pos_y: float) -> None:
    panel._draft_overlay_pos_x = max(0.0, min(1.0, float(pos_x)))
    panel._draft_overlay_pos_y = max(0.0, min(1.0, float(pos_y)))
    refresh_overlay_pos_buttons(
        panel,
    )


def refresh_overlay_pos_buttons(panel) -> None:
    matched = None
    for key, px, py in OVERLAY_POSITION_PRESETS:
        if (
            abs(panel._draft_overlay_pos_x - px) <= 0.03
            and abs(panel._draft_overlay_pos_y - py) <= 0.03
        ):
            matched = key
            break
    panel._style_segmented_buttons(panel._overlay_pos_buttons, matched)


def refresh_overlay_preview(panel) -> None:
    opacity = max(
        MIN_IDLE_OVERLAY_OPACITY,
        min(MAX_IDLE_OVERLAY_OPACITY, panel.idle_opacity_scale.get_value() / 100.0),
    )
    size_pct = max(
        MIN_IDLE_OVERLAY_SIZE_PCT,
        min(
            MAX_IDLE_OVERLAY_SIZE_PCT,
            int(round(panel.idle_overlay_size_scale.get_value())),
        ),
    )
    panel.overlay_size_preview.set_preview(
        panel._draft_overlay_color,
        opacity,
        size_pct,
        pos_x=panel._draft_overlay_pos_x,
        pos_y=panel._draft_overlay_pos_y,
    )


def on_preview_overlay_clicked(panel, _btn: Gtk.Button) -> None:
    if panel.on_preview_idle_overlay:
        opacity = max(
            MIN_IDLE_OVERLAY_OPACITY,
            min(MAX_IDLE_OVERLAY_OPACITY, panel.idle_opacity_scale.get_value() / 100.0),
        )
        size_pct = max(
            MIN_IDLE_OVERLAY_SIZE_PCT,
            min(
                MAX_IDLE_OVERLAY_SIZE_PCT,
                int(round(panel.idle_overlay_size_scale.get_value())),
            ),
        )
        panel.on_preview_idle_overlay(
            panel._draft_overlay_color,
            opacity,
            size_pct,
            panel._draft_overlay_pos_x,
            panel._draft_overlay_pos_y,
        )
