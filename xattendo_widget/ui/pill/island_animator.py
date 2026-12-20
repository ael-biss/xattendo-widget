"""Dynamic Island pill animations: elastic event pulses, smooth segment reveals, and sync states."""

from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

_PULSE_CLASSES = (
    "island-pulse",
    "island-pulse-cyan",
    "island-pulse-green",
    "island-pulse-amber",
)

_KIND_TO_STYLE = {
    "sync": ("island-pulse-cyan", "active"),
    "unlock": ("island-pulse-cyan", "active"),
    "done": ("island-pulse-green", "done"),
    "locked": ("island-pulse-amber", "locked"),
}


class PillIslandAnimator:
    """Coordinates Dynamic Island micro-animations on PillWindow."""

    def __init__(self, pill) -> None:
        self.pill = pill
        self._pulse_source_id: Optional[int] = None
        self._name_hide_source_id: Optional[int] = None
        self._eta_hide_source_id: Optional[int] = None
        self._prev_daily_done: Optional[bool] = None
        self._prev_locked_now: Optional[bool] = None
        self._expanded: bool = False

    def cleanup(self) -> None:
        for attr in ("_pulse_source_id", "_name_hide_source_id", "_eta_hide_source_id"):
            sid = getattr(self, attr, None)
            if sid is not None:
                try:
                    GLib.source_remove(sid)
                except Exception:
                    pass
                setattr(self, attr, None)

    def set_hovered(self, hovered: bool) -> None:
        val = bool(hovered)
        ctx = self.pill.pill.get_style_context()
        if val:
            ctx.add_class("xattendo-pill-hover")
        else:
            ctx.remove_class("xattendo-pill-hover")
        if hasattr(self.pill, "ring_widget"):
            self.pill.ring_widget.set_hovered(val)

    def set_expanded(self, expanded: bool) -> None:
        val = bool(expanded)
        if val == self._expanded:
            return
        self._expanded = val
        ctx = self.pill.pill.get_style_context()
        if val:
            ctx.add_class("island-expanded")
        else:
            ctx.remove_class("island-expanded")

    def set_syncing(self, syncing: bool) -> None:
        val = bool(syncing)
        if hasattr(self.pill, "ring_widget"):
            self.pill.ring_widget.set_syncing(val)
        popup = getattr(self.pill, "popup_win", None)
        if popup is not None and hasattr(popup, "refresh_icon"):
            popup.refresh_icon.set_spinning(val)

    def trigger_pulse(self, kind: str = "sync", duration_ms: int = 850) -> None:
        if getattr(self.pill, "_cleaned_up", False):
            return
        if self._pulse_source_id is not None:
            GLib.source_remove(self._pulse_source_id)
            self._pulse_source_id = None

        color_cls, ring_kind = _KIND_TO_STYLE.get(kind, ("island-pulse-cyan", "active"))
        ctx = self.pill.pill.get_style_context()
        for cls in _PULSE_CLASSES:
            ctx.remove_class(cls)
        ctx.add_class("island-pulse")
        ctx.add_class(color_cls)

        if hasattr(self.pill, "ring_widget"):
            self.pill.ring_widget.trigger_burst(ring_kind)

        self._pulse_source_id = GLib.timeout_add(
            max(200, int(duration_ms)), self._end_pulse
        )

    def _end_pulse(self) -> bool:
        self._pulse_source_id = None
        if getattr(self.pill, "_cleaned_up", False):
            return False
        ctx = self.pill.pill.get_style_context()
        for cls in _PULSE_CLASSES:
            ctx.remove_class(cls)
        return False

    def observe_tick_transition(self, daily_done: bool, locked_now: bool) -> None:
        prev_done = self._prev_daily_done
        prev_locked = self._prev_locked_now
        self._prev_daily_done = bool(daily_done)
        self._prev_locked_now = bool(locked_now)

        if prev_done is False and daily_done:
            self.trigger_pulse("done", duration_ms=1100)
        elif prev_locked is True and not locked_now:
            self.trigger_pulse("unlock", duration_ms=750)
        elif prev_locked is False and locked_now:
            self.trigger_pulse("locked", duration_ms=750)

    def update_name_segment(self, name_text: Optional[str]) -> None:
        revealer: Optional[Gtk.Revealer] = getattr(self.pill, "_name_revealer", None)
        if name_text is not None:
            if self._name_hide_source_id is not None:
                GLib.source_remove(self._name_hide_source_id)
                self._name_hide_source_id = None
            self.pill.name_lbl.set_text(name_text)
            self.pill.name_lbl.show()
            self.pill.sep_lbl.show()
            if revealer is not None:
                revealer.show()
                revealer.set_reveal_child(True)
            return

        if revealer is None or not self.pill.name_lbl.get_visible():
            self.pill.name_lbl.hide()
            self.pill.sep_lbl.hide()
            if revealer is not None:
                revealer.set_reveal_child(False)
                revealer.hide()
            return

        revealer.set_reveal_child(False)
        if self._name_hide_source_id is None:
            self._name_hide_source_id = GLib.timeout_add(
                230, self._finish_hide_name_segment
            )

    def _finish_hide_name_segment(self) -> bool:
        self._name_hide_source_id = None
        if getattr(self.pill, "_cleaned_up", False):
            return False
        revealer: Optional[Gtk.Revealer] = getattr(self.pill, "_name_revealer", None)
        if revealer is not None and not revealer.get_reveal_child():
            self.pill.name_lbl.hide()
            self.pill.sep_lbl.hide()
            revealer.hide()
        return False

    def update_eta_segment(self, eta_text: Optional[str]) -> None:
        revealer: Optional[Gtk.Revealer] = getattr(self.pill, "_eta_revealer", None)
        if eta_text is not None:
            if self._eta_hide_source_id is not None:
                GLib.source_remove(self._eta_hide_source_id)
                self._eta_hide_source_id = None
            self.pill.eta_lbl.set_text(eta_text)
            self.pill.eta_lbl.show()
            if revealer is not None:
                revealer.show()
                revealer.set_reveal_child(True)
            return

        if revealer is None or not self.pill.eta_lbl.get_visible():
            self.pill.eta_lbl.hide()
            if revealer is not None:
                revealer.set_reveal_child(False)
                revealer.hide()
            return

        revealer.set_reveal_child(False)
        if self._eta_hide_source_id is None:
            self._eta_hide_source_id = GLib.timeout_add(
                230, self._finish_hide_eta_segment
            )

    def _finish_hide_eta_segment(self) -> bool:
        self._eta_hide_source_id = None
        if getattr(self.pill, "_cleaned_up", False):
            return False
        revealer: Optional[Gtk.Revealer] = getattr(self.pill, "_eta_revealer", None)
        if revealer is not None and not revealer.get_reveal_child():
            self.pill.eta_lbl.hide()
            revealer.hide()
        return False
