"""Reusable GTK3 controls, formatters, and disclosure helpers for SettingsPanel."""

from typing import Callable, Dict, List, Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango

from xattendo_widget.constants import (
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    MAX_MANUAL_DAILY_TARGET_MINUTES,
    MIN_MANUAL_DAILY_TARGET_MINUTES,
)


def _format_hm_colon(minutes: int) -> str:
    hrs, mins = divmod(max(0, int(minutes)), 60)
    return f"{hrs:02d}:{mins:02d}"


def _format_tile_hm(minutes: int) -> str:
    hrs, mins = divmod(max(0, int(minutes)), 60)
    return f"{hrs}h {mins:02d}"


def _format_hm_padded(seconds: float) -> str:
    total_min = max(0, int(round(float(seconds) / 60.0)))
    hrs, mins = divmod(total_min, 60)
    return f"{hrs}h {mins:02d}m"


def _format_hours_compact_min(minutes: int) -> str:
    hrs, mins = divmod(max(0, int(minutes)), 60)
    return f"{hrs}h" if mins == 0 else f"{hrs}h {mins:02d}m"


class DurationStepper(Gtk.Box):
    """Compact '- HH:MM +' (or '- Xh +') stepper widget for target durations."""

    def __init__(
        self,
        initial_minutes: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
        step_minutes: int = 15,
        on_changed: Optional[Callable[[int], None]] = None,
        min_minutes: int = MIN_MANUAL_DAILY_TARGET_MINUTES,
        max_minutes: int = MAX_MANUAL_DAILY_TARGET_MINUTES,
        format_mode: str = "hm_colon",
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.get_style_context().add_class("xattendo-stepper")
        self._step = max(1, int(step_minutes))
        self._min_minutes = int(min_minutes)
        self._max_minutes = max(self._min_minutes, int(max_minutes))
        self._format_mode = format_mode
        self._minutes = max(
            self._min_minutes, min(self._max_minutes, int(initial_minutes))
        )
        self._on_changed = on_changed

        self.minus_btn = Gtk.Button(label="−")
        self.minus_btn.get_style_context().add_class("xattendo-stepper-btn")
        self.minus_btn.connect("clicked", lambda *_: self._nudge(-self._step))

        self.val_lbl = Gtk.Label(label=self._format_val(self._minutes))
        self.val_lbl.set_direction(Gtk.TextDirection.LTR)
        self.val_lbl.set_width_chars(5)
        self.val_lbl.get_style_context().add_class("xattendo-stepper-val")

        self.plus_btn = Gtk.Button(label="+")
        self.plus_btn.get_style_context().add_class("xattendo-stepper-btn")
        self.plus_btn.connect("clicked", lambda *_: self._nudge(self._step))

        self.pack_start(self.minus_btn, False, False, 0)
        self.pack_start(self.val_lbl, False, False, 0)
        self.pack_start(self.plus_btn, False, False, 0)

    def _format_val(self, minutes: int) -> str:
        if self._format_mode == "hours_compact":
            return _format_hours_compact_min(minutes)
        return _format_hm_colon(minutes)

    def set_bounds(self, min_minutes: int, max_minutes: int) -> None:
        self._min_minutes = int(min_minutes)
        self._max_minutes = max(self._min_minutes, int(max_minutes))
        if self._minutes < self._min_minutes or self._minutes > self._max_minutes:
            self.set_minutes(self._minutes, notify=False)
        else:
            self._sync_btn_sensitivity()

    def _sync_btn_sensitivity(self) -> None:
        self.minus_btn.set_sensitive(self._minutes > self._min_minutes)
        self.plus_btn.set_sensitive(self._minutes < self._max_minutes)

    def get_minutes(self) -> int:
        return self._minutes

    def set_minutes(
        self, minutes: int, notify: bool = False, allow_zero: bool = False
    ) -> None:
        if allow_zero and int(minutes) <= 0:
            clamped = 0
        else:
            clamped = max(self._min_minutes, min(self._max_minutes, int(minutes)))
        formatted = self._format_val(clamped)
        if clamped != self._minutes or self.val_lbl.get_text() != formatted:
            self._minutes = clamped
            self.val_lbl.set_text(formatted)
            if notify and self._on_changed:
                self._on_changed(self._minutes)
        self._sync_btn_sensitivity()

    def _nudge(self, delta: int) -> None:
        self.set_minutes(self._minutes + delta, notify=True)


def make_divider() -> Gtk.Box:
    div = Gtk.Box()
    div.get_style_context().add_class("xattendo-hero-divider")
    return div


def show_no_show_all_box(box: Gtk.Container) -> None:
    for child in box.get_children():
        if not child.get_no_show_all():
            child.show_all()
    box.show()


def set_disclosure_open(
    btn: Gtk.Button,
    chevron_lbl: Gtk.Label,
    revealer: Gtk.Revealer,
    open_state: bool,
) -> None:
    revealer.set_reveal_child(bool(open_state))
    ctx = btn.get_style_context()
    if open_state:
        ctx.add_class("expanded")
        chevron_lbl.set_text("⌄")
    else:
        ctx.remove_class("expanded")
        chevron_lbl.set_text("›")


def build_disclosure_row(
    disclosures: List[Tuple[Gtk.Button, Gtk.Label, Gtk.Revealer]],
    content: Gtk.Widget,
    on_toggled: Optional[Callable[[bool], None]] = None,
) -> Tuple[Gtk.Box, Gtk.Button, Gtk.Label, Gtk.Label, Gtk.Label, Gtk.Revealer]:
    wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

    btn = Gtk.Button()
    btn.get_style_context().add_class("xattendo-disclosure-btn")
    btn.set_halign(Gtk.Align.FILL)

    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    title_lbl = Gtk.Label(xalign=0)
    title_lbl.get_style_context().add_class("xattendo-disclosure-title")
    summary_lbl = Gtk.Label(xalign=1)
    summary_lbl.get_style_context().add_class("xattendo-disclosure-summary")
    summary_lbl.set_ellipsize(Pango.EllipsizeMode.END)
    chevron_lbl = Gtk.Label(label="›")
    chevron_lbl.get_style_context().add_class("xattendo-disclosure-chevron")
    chevron_lbl.set_valign(Gtk.Align.CENTER)

    row.pack_start(title_lbl, True, True, 0)
    row.pack_end(chevron_lbl, False, False, 0)
    row.pack_end(summary_lbl, False, False, 4)
    btn.add(row)

    inner_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    inner_wrap.set_margin_top(8)
    inner_wrap.add(content)

    revealer = Gtk.Revealer()
    revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
    revealer.set_transition_duration(160)
    revealer.set_reveal_child(False)
    revealer.add(inner_wrap)

    def _toggle(_b: Gtk.Button) -> None:
        new_state = not revealer.get_reveal_child()
        set_disclosure_open(btn, chevron_lbl, revealer, new_state)
        if on_toggled is not None:
            on_toggled(new_state)

    btn.connect("clicked", _toggle)
    wrap.pack_start(btn, False, False, 0)
    wrap.pack_start(revealer, False, False, 0)
    disclosures.append((btn, chevron_lbl, revealer))
    return (wrap, btn, title_lbl, summary_lbl, chevron_lbl, revealer)


def style_segmented_buttons(
    mapping: Dict[object, Gtk.Button], active_key: object
) -> None:
    for key, btn in mapping.items():
        ctx = btn.get_style_context()
        if key == active_key:
            ctx.add_class("active")
        else:
            ctx.remove_class("active")
