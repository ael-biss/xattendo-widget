"""OverlaySizePreview interactive screen-overlay position and size widget."""

from typing import Callable, Optional, Tuple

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
    MAX_IDLE_OVERLAY_OPACITY,
    MAX_IDLE_OVERLAY_SIZE_PCT,
    MIN_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_SIZE_PCT,
)
from xattendo_widget.models import normalize_hex_color, parse_hex_color
from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect


class OverlaySizePreview(Gtk.DrawingArea):
    """Mini monitor thumbnail previewing overlay size, position, color, and opacity (draggable)."""

    def __init__(
        self,
        width: int = 116,
        height: int = 66,
        on_position_changed: Optional[Callable[[float, float], None]] = None,
    ) -> None:
        super().__init__()
        self._color_hex: str = DEFAULT_IDLE_OVERLAY_COLOR
        self._rgb: Tuple[float, float, float] = parse_hex_color(self._color_hex)
        self._opacity: float = DEFAULT_IDLE_OVERLAY_OPACITY
        self._size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT
        self._pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X
        self._pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y
        self._dragging: bool = False
        self._on_position_changed = on_position_changed
        self.set_size_request(width, height)
        self.set_valign(Gtk.Align.CENTER)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("button-press-event", self._on_button_press)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-release-event", self._on_button_release)

    def set_preview(
        self,
        color_hex: str,
        opacity: float,
        size_pct: int,
        pos_x: Optional[float] = None,
        pos_y: Optional[float] = None,
    ) -> None:
        self._color_hex = normalize_hex_color(color_hex, DEFAULT_IDLE_OVERLAY_COLOR)
        self._rgb = parse_hex_color(self._color_hex)
        self._opacity = max(
            MIN_IDLE_OVERLAY_OPACITY, min(MAX_IDLE_OVERLAY_OPACITY, float(opacity))
        )
        self._size_pct = max(
            MIN_IDLE_OVERLAY_SIZE_PCT, min(MAX_IDLE_OVERLAY_SIZE_PCT, int(size_pct))
        )
        if pos_x is not None:
            self._pos_x = max(0.0, min(1.0, float(pos_x)))
        if pos_y is not None:
            self._pos_y = max(0.0, min(1.0, float(pos_y)))
        self.queue_draw()

    def _box_metrics(
        self, w: float, h: float
    ) -> Tuple[float, float, float, float, float]:
        pad = 6.0
        inner_w = max(8.0, w - 2.0 * pad)
        inner_h = max(8.0, h - 2.0 * pad)
        frac = self._size_pct / 100.0
        ow = (
            inner_w
            if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT
            else max(10.0, inner_w * frac)
        )
        oh = (
            inner_h
            if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT
            else max(8.0, inner_h * frac)
        )
        return (pad, inner_w, inner_h, ow, oh)

    def _update_pos_from_pointer(self, ex: float, ey: float) -> None:
        if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT:
            return
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        pad, inner_w, inner_h, ow, oh = self._box_metrics(w, h)
        avail_x = max(1.0, inner_w - ow)
        avail_y = max(1.0, inner_h - oh)
        px = max(0.0, min(1.0, (ex - pad - ow / 2.0) / avail_x))
        py = max(0.0, min(1.0, (ey - pad - oh / 2.0) / avail_y))
        self._pos_x = round(px, 2)
        self._pos_y = round(py, 2)
        self.queue_draw()
        if self._on_position_changed is not None:
            self._on_position_changed(self._pos_x, self._pos_y)

    def _on_button_press(self, _widget, event) -> bool:
        if event.button == 1 and self._size_pct < MAX_IDLE_OVERLAY_SIZE_PCT:
            self._dragging = True
            self._update_pos_from_pointer(event.x, event.y)
            return True
        return False

    def _on_motion(self, _widget, event) -> bool:
        if self._dragging:
            self._update_pos_from_pointer(event.x, event.y)
            return True
        return False

    def _on_button_release(self, _widget, event) -> bool:
        if event.button == 1 and self._dragging:
            self._dragging = False
            self._update_pos_from_pointer(event.x, event.y)
            return True
        return False

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 10 or h <= 10:
            return False

        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        # Monitor frame
        ctx.set_source_rgb(0.043, 0.071, 0.125)  # #0B1220
        _rounded_rect(ctx, 0.5, 0.5, w - 1.0, h - 1.0, 8.0)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.133, 0.188, 0.286)  # #223049
        ctx.set_line_width(1.0)
        ctx.stroke()

        # Scaled & positioned overlay rectangle inside frame
        pad, inner_w, inner_h, ow, oh = self._box_metrics(w, h)
        if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT:
            ox = (w - ow) / 2.0
            oy = (h - oh) / 2.0
        else:
            ox = pad + (inner_w - ow) * self._pos_x
            oy = pad + (inner_h - oh) * self._pos_y
        rad = 4.0 if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT else 3.0

        r, g, b = self._rgb
        fill_a = max(0.18, min(0.85, self._opacity * 1.4))
        ctx.set_source_rgba(r, g, b, fill_a)
        _rounded_rect(ctx, ox, oy, ow, oh, rad)
        ctx.fill_preserve()
        ctx.set_source_rgba(r, g, b, min(0.95, fill_a + 0.30))
        ctx.set_line_width(1.4)
        ctx.stroke()
        return False
