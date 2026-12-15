"""DayTimeline 24-hour activity strip widget."""

import datetime
from typing import List, Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from xattendo_widget.core.calculator import campus_now, campus_zone
from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect


class DayTimeline(Gtk.DrawingArea):
    """Horizontal daily activity timeline with sky-blue active blocks and green 'now' marker."""

    def __init__(self) -> None:
        super().__init__()
        self._win_start: float = 0.0
        self._win_end: float = 1.0
        self._segments: List[Tuple[float, float]] = []
        self._now_ts: float = 0.0
        self._eta_ts: Optional[float] = None
        self.set_size_request(-1, 40)
        self.connect("draw", self._on_draw)

    def set_timeline(
        self,
        win_start: float,
        win_end: float,
        segments: List[Tuple[float, float]],
        now_ts: float,
        eta_ts: Optional[float] = None,
    ) -> None:
        self._win_start = float(win_start)
        self._win_end = max(float(win_start) + 1.0, float(win_end))
        self._segments = list(segments)
        self._now_ts = float(now_ts)
        self._eta_ts = float(eta_ts) if eta_ts is not None else None
        self.queue_draw()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 10 or h <= 10:
            return False

        bar_h = 22.0
        span = max(1.0, self._win_end - self._win_start)

        # Background track (#0B1220)
        ctx.set_source_rgb(0.043, 0.071, 0.125)
        _rounded_rect(ctx, 0.0, 0.0, w, bar_h, 6.0)
        ctx.fill()

        # Active sky-blue blocks (#4FB3FF)
        ctx.set_source_rgb(0.310, 0.702, 1.000)
        for a, b in self._segments:
            x1 = max(0.0, min(w, ((a - self._win_start) / span) * w))
            x2 = max(0.0, min(w, ((b - self._win_start) / span) * w))
            seg_w = max(2.0, x2 - x1)
            if x1 + seg_w > w:
                seg_w = max(1.0, w - x1)
            _rounded_rect(ctx, x1, 0.0, seg_w, bar_h, 4.0)
            ctx.fill()

        # Mint 'now' marker (#ACF0C9)
        if self._win_start <= self._now_ts <= self._win_end:
            nx = ((self._now_ts - self._win_start) / span) * w
            nx = max(1.0, min(w - 2.0, nx))
            ctx.set_source_rgb(0.675, 0.941, 0.788)
            ctx.rectangle(nx - 1.0, 0.0, 2.0, bar_h)
            ctx.fill()

        # Subtle emerald 'ETA' goal marker (#3D9268)
        if (
            self._eta_ts is not None
            and self._win_start <= self._eta_ts <= self._win_end
        ):
            ex = ((self._eta_ts - self._win_start) / span) * w
            ex = max(2.0, min(w - 2.0, ex))
            ctx.save()
            ctx.set_source_rgba(0.239, 0.573, 0.408, 0.95)
            ctx.set_line_width(1.5)
            ctx.move_to(ex, 0.0)
            ctx.line_to(ex, bar_h)
            ctx.stroke()
            ctx.restore()

        # Time tick labels (#9AA9C0)
        zone = campus_zone()
        ctx.select_font_face(
            "JetBrains Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL
        )
        ctx.set_font_size(10.0)
        ctx.set_source_rgb(0.604, 0.663, 0.753)

        for idx in range(4):
            frac = idx / 3.0
            tick_ts = self._win_start + frac * span
            label = campus_now(datetime.datetime.fromtimestamp(tick_ts, zone)).strftime(
                "%H:%M"
            )
            ext = ctx.text_extents(label)
            if idx == 0:
                tx = 0.0
            elif idx == 3:
                tx = max(0.0, w - ext.width)
            else:
                tx = max(0.0, min(w - ext.width, frac * w - ext.width / 2.0))
            ctx.move_to(tx, bar_h + 13.0)
            ctx.show_text(label)

        return False
