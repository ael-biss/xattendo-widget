"""Spring expand/collapse and horizontal width-morph animator for PopupWindow."""

import time
from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from xattendo_widget.ui.animations import (
    FrameTicker,
    clamp01,
    ease_in_cubic,
    ease_out_back,
    ease_out_cubic,
    ease_out_quint,
    lerp,
)


class PopupIslandAnimator:
    """Drives Dynamic Island spring open, smooth retract close, and width morphing."""

    OPEN_DURATION = 0.24
    CLOSE_DURATION = 0.14
    MORPH_DURATION = 0.20

    def __init__(self, popup) -> None:
        self.popup = popup
        self._mode: Optional[str] = None  # "open" | "close" | "morph"
        self._start_mono: float = 0.0
        self._target_x: int = 0
        self._target_y: int = 0
        self._start_y: int = 0
        self._opening_below: bool = True
        self._start_w: int = 360
        self._target_w: int = 360
        self._ticker = FrameTicker(self._on_frame, interval_ms=16)

    @property
    def is_closing(self) -> bool:
        return self._mode == "close"

    def _set_anchor_expanded(self, expanded: bool) -> None:
        anchor = getattr(self.popup, "_anchor_window", None)
        if anchor is not None and hasattr(anchor, "island_animator"):
            anchor.island_animator.set_expanded(expanded)

    def _set_opacity(self, value: float) -> None:
        try:
            Gtk.Widget.set_opacity(self.popup, max(0.0, min(1.0, float(value))))
        except Exception:
            pass

    def cancel(self, reset_opacity: bool = True) -> None:
        self._ticker.stop()
        self._mode = None
        if reset_opacity:
            self._set_opacity(1.0)

    def notify_hidden(self) -> None:
        self.cancel(reset_opacity=True)
        self._set_anchor_expanded(False)

    def animate_open(
        self, target_x: int, target_y: int, opening_below: bool = True
    ) -> None:
        self.cancel(reset_opacity=False)
        self._set_anchor_expanded(True)
        self._mode = "open"
        self._start_mono = time.monotonic()
        self._target_x = int(target_x)
        self._target_y = int(target_y)
        self._opening_below = bool(opening_below)
        offset = -14 if self._opening_below else 14
        self._start_y = self._target_y + offset

        self.popup.move(self._target_x, self._start_y)
        self._set_opacity(0.05)
        self._ticker.start()

    def animate_close(self) -> None:
        if not self.popup.get_visible():
            return
        if self._mode == "close":
            return
        self.cancel(reset_opacity=False)
        self._mode = "close"
        self._start_mono = time.monotonic()
        cur_x, cur_y = self.popup.get_position()
        self._target_x = int(cur_x)
        self._start_y = int(cur_y)
        offset = -10 if self._opening_below else 10
        self._target_y = self._start_y + offset
        self._set_anchor_expanded(False)
        self._ticker.start()

    def animate_width_morph(self, start_w: int, target_w: int) -> None:
        if start_w == target_w or not self.popup.get_visible():
            self.popup.card.set_size_request(target_w, -1)
            return
        # Avoid fighting an active close animation
        if self._mode == "close":
            self.popup.card.set_size_request(target_w, -1)
            return
        self.cancel(reset_opacity=True)
        self._mode = "morph"
        self._start_mono = time.monotonic()
        self._start_w = int(start_w)
        self._target_w = int(target_w)
        self._ticker.start()

    def _on_frame(self, _dt: float) -> bool:
        elapsed = time.monotonic() - self._start_mono
        if self._mode == "open":
            if not self.popup.get_visible():
                self._mode = None
                return False
            p = clamp01(elapsed / self.OPEN_DURATION)
            y_eased = ease_out_back(p, overshoot=1.22)
            op_eased = ease_out_cubic(min(1.0, p * 1.45))
            cur_y = int(round(lerp(self._start_y, self._target_y, y_eased)))
            self.popup.move(self._target_x, cur_y)
            self._set_opacity(max(0.05, min(1.0, op_eased)))
            if p >= 1.0:
                self.popup.move(self._target_x, self._target_y)
                self._set_opacity(1.0)
                self._mode = None
                return False
            return True

        if self._mode == "close":
            if not self.popup.get_visible():
                self._mode = None
                return False
            p = clamp01(elapsed / self.CLOSE_DURATION)
            e = ease_in_cubic(p)
            cur_y = int(round(lerp(self._start_y, self._target_y, e)))
            self.popup.move(self._target_x, cur_y)
            self._set_opacity(max(0.0, 1.0 - e))
            if p >= 1.0:
                self._mode = None
                self.popup.hide()
                return False
            return True

        if self._mode == "morph":
            if not self.popup.get_visible():
                self._mode = None
                return False
            p = clamp01(elapsed / self.MORPH_DURATION)
            e = ease_out_quint(p)
            cur_w = int(round(lerp(self._start_w, self._target_w, e)))
            self.popup.card.set_size_request(cur_w, -1)
            self.popup.resize(1, 1)
            if self.popup._anchor_window is not None:
                self.popup.position_near(self.popup._anchor_window)
            if p >= 1.0:
                self.popup.card.set_size_request(self._target_w, -1)
                self.popup.resize(1, 1)
                if self.popup._anchor_window is not None:
                    GLib.idle_add(self.popup._reposition_near_anchor)
                self._mode = None
                return False
            return True

        return False
