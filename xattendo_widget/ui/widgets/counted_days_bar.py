"""CountedDaysBar 7-slot period progress widget."""

from typing import Iterable, List, Optional, Set, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect


class CountedDaysBar(Gtk.DrawingArea):
    """7-segment horizontal progress indicator with numbered/initialed days, off-day markers, and active highlight."""

    def __init__(self, show_labels: bool = True) -> None:
        super().__init__()
        self._counted = 0
        self._total = 7
        self._current_day: Optional[int] = None
        self._today_done = False
        self._skipped_indices: Set[int] = set()
        self._show_labels: bool = bool(show_labels)
        self._day_labels: Optional[List[str]] = None
        self.set_size_request(-1, 24)
        self.connect("draw", self._on_draw)

    def set_show_labels(self, show: bool) -> None:
        val = bool(show)
        if val != self._show_labels:
            self._show_labels = val
            self.queue_draw()

    def set_days(
        self,
        counted: int,
        total: int = 7,
        current_day: Optional[int] = None,
        today_done: bool = False,
        skipped_indices: Optional[Iterable[int]] = None,
        day_labels: Optional[Iterable[str]] = None,
    ) -> None:
        self._counted = max(0, int(counted))
        self._total = max(1, int(total))
        self._current_day = (
            max(1, min(self._total, int(current_day)))
            if current_day is not None
            else None
        )
        self._today_done = bool(today_done)
        self._skipped_indices = {
            int(i) for i in (skipped_indices or ()) if 0 <= int(i) < self._total
        }
        self._day_labels = list(day_labels) if day_labels is not None else None
        self.queue_draw()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 10 or h <= 4:
            return False

        gap = 5.0
        seg_h = 5.5
        y = 3.0
        seg_w = max(4.0, (w - gap * (self._total - 1)) / self._total)
        cur_idx = (self._current_day - 1) if self._current_day is not None else -1

        ctx.select_font_face(
            "JetBrains Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD
        )
        ctx.set_font_size(9.0)

        for i in range(self._total):
            x = i * (seg_w + gap)
            is_cur = i == cur_idx
            is_counted = i < self._counted
            is_skipped = i in self._skipped_indices

            if is_cur:
                if is_skipped and not self._today_done:
                    ctx.set_source_rgb(0.141, 0.114, 0.043)  # #241D0B off-day fill
                    _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                    ctx.fill()
                    ctx.set_source_rgb(0.984, 0.847, 0.463)  # #FBD876 border
                elif self._today_done or is_counted:
                    ctx.set_source_rgb(0.675, 0.941, 0.788)  # #ACF0C9 mint
                    _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                    ctx.fill()
                    ctx.set_source_rgb(0.239, 0.573, 0.408)  # #3D9268
                else:
                    ctx.set_source_rgb(0.078, 0.125, 0.212)  # #142036 active today fill
                    _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                    ctx.fill()
                    ctx.set_source_rgb(0.310, 0.702, 1.000)  # #4FB3FF border
                ctx.set_line_width(1.2)
                _rounded_rect(
                    ctx, x + 0.5, y + 0.5, max(2.0, seg_w - 1.0), seg_h - 1.0, 2.2
                )
                ctx.stroke()
            elif is_counted:
                ctx.set_source_rgb(0.310, 0.702, 1.000)  # #4FB3FF
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                ctx.fill()
            elif is_skipped:
                ctx.set_source_rgb(0.098, 0.133, 0.204)
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                ctx.fill()
                ctx.set_source_rgba(
                    0.984, 0.847, 0.463, 0.55
                )  # #FBD876 off-day outline
                ctx.set_line_width(1.0)
                _rounded_rect(
                    ctx, x + 0.5, y + 0.5, max(2.0, seg_w - 1.0), seg_h - 1.0, 2.2
                )
                ctx.stroke()
            else:
                ctx.set_source_rgb(0.133, 0.188, 0.286)  # #223049
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                ctx.fill()

            if self._show_labels:
                if self._day_labels and len(self._day_labels) >= self._total:
                    lbl_str = self._day_labels[i]
                else:
                    lbl_str = str(i + 1)
                ext = ctx.text_extents(lbl_str)
                tx = x + (seg_w - ext.width) / 2.0 - ext.x_bearing
                ty = y + seg_h + 11.5
                if is_cur:
                    if is_skipped and not self._today_done:
                        ctx.set_source_rgb(0.984, 0.847, 0.463)  # #FBD876
                    elif self._today_done or is_counted:
                        ctx.set_source_rgb(0.675, 0.941, 0.788)  # #ACF0C9
                    else:
                        ctx.set_source_rgb(0.310, 0.702, 1.000)  # #4FB3FF
                elif is_skipped:
                    ctx.set_source_rgba(0.984, 0.847, 0.463, 0.75)  # #FBD876
                elif is_counted:
                    ctx.set_source_rgb(0.604, 0.663, 0.753)  # #9AA9C0
                else:
                    ctx.set_source_rgb(0.420, 0.490, 0.600)
                ctx.move_to(tx, ty)
                ctx.show_text(lbl_str)

        return False
