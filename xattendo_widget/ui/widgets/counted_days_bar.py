"""Animated Dynamic Island CountedDaysBar 7-slot period progress widget with daily hours on hover."""

from typing import Iterable, List, Optional, Set

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk

from xattendo_widget.ui.animations import FrameTicker, approach_exp
from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect


def _format_day_slot_hours(hours: Optional[float], is_skipped: bool) -> str:
    if hours is None:
        return "Off" if is_skipped else "—"
    val = max(0.0, float(hours))
    if val < 0.05:
        return "Off" if is_skipped else "0h"
    if abs(val - round(val)) < 0.08:
        return f"{int(round(val))}h"
    return f"{val:.1f}h"


class CountedDaysBar(Gtk.DrawingArea):
    """7-segment horizontal progress indicator revealing weekday & logged hours on hover."""

    def __init__(self, show_labels: bool = True) -> None:
        super().__init__()
        self._counted = 0
        self._total = 7
        self._current_day: Optional[int] = None
        self._today_done = False
        self._skipped_indices: Set[int] = set()
        self._show_labels: bool = bool(show_labels)
        self._label_alpha: float = 1.0 if show_labels else 0.0
        self._day_labels: Optional[List[str]] = None
        self._day_hours: Optional[List[Optional[float]]] = None
        self._day_counted: Optional[List[bool]] = None
        self._hovered_index: Optional[int] = None
        self._ticker = FrameTicker(self._on_anim_frame, interval_ms=16)
        self.set_size_request(-1, 36)
        self.connect("draw", self._on_draw)
        self.connect("map", lambda *_: self._ensure_ticker())
        self.connect("unmap", lambda *_: self._ticker.stop())
        self.connect("destroy", lambda *_: self._ticker.stop())

    def _needs_animation(self) -> bool:
        target = 1.0 if self._show_labels else 0.0
        return self.get_mapped() and abs(self._label_alpha - target) > 0.01

    def _ensure_ticker(self) -> None:
        if self._needs_animation():
            self._ticker.start()

    def set_show_labels(self, show: bool) -> None:
        val = bool(show)
        if not val:
            self._hovered_index = None
        if val != self._show_labels:
            self._show_labels = val
            if not self.get_mapped():
                self._label_alpha = 1.0 if val else 0.0
            self.queue_draw()
            self._ensure_ticker()

    def set_hovered_index(self, idx: Optional[int]) -> bool:
        norm = idx if (idx is not None and 0 <= idx < self._total) else None
        if norm != self._hovered_index:
            self._hovered_index = norm
            self.queue_draw()
            return True
        return False

    def index_at_x(self, local_x: float) -> Optional[int]:
        w = float(self.get_allocated_width())
        if w <= 10 or self._total <= 0 or local_x < 0.0 or local_x > w:
            return None
        gap = 5.0
        seg_w = max(4.0, (w - gap * (self._total - 1)) / self._total)
        stride = seg_w + gap
        idx = int(local_x // stride)
        if 0 <= idx < self._total:
            return idx
        return None

    def set_days(
        self,
        counted: int,
        total: int = 7,
        current_day: Optional[int] = None,
        today_done: bool = False,
        skipped_indices: Optional[Iterable[int]] = None,
        day_labels: Optional[Iterable[str]] = None,
        day_hours: Optional[Iterable[Optional[float]]] = None,
        day_counted: Optional[Iterable[bool]] = None,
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
        self._day_hours = list(day_hours) if day_hours is not None else None
        self._day_counted = list(day_counted) if day_counted is not None else None
        self.queue_draw()

    def _on_anim_frame(self, dt: float) -> bool:
        target = 1.0 if self._show_labels else 0.0
        self._label_alpha = approach_exp(self._label_alpha, target, 16.0, dt)
        if abs(self._label_alpha - target) < 0.01:
            self._label_alpha = target
        self.queue_draw()
        return self._needs_animation()

    def _is_slot_counted(self, i: int) -> bool:
        if self._day_counted and i < len(self._day_counted):
            return bool(self._day_counted[i])
        return i < self._counted

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 10 or h <= 4:
            return False

        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        gap = 5.0
        seg_h = 5.5
        y = 3.0
        seg_w = max(4.0, (w - gap * (self._total - 1)) / self._total)
        cur_idx = (self._current_day - 1) if self._current_day is not None else -1

        for i in range(self._total):
            x = i * (seg_w + gap)
            is_cur = i == cur_idx
            is_counted = self._is_slot_counted(i)
            is_skipped = i in self._skipped_indices
            is_hov = self._hovered_index == i and self._label_alpha > 0.05

            if is_hov:
                ctx.set_source_rgba(0.220, 0.741, 0.973, 0.22 * self._label_alpha)
                _rounded_rect(ctx, x - 1.5, y - 1.5, seg_w + 3.0, seg_h + 3.0, 3.8)
                ctx.fill()

            if is_cur:
                if is_skipped and not self._today_done:
                    ctx.set_source_rgba(1.000, 0.839, 0.039, 0.14)
                    _rounded_rect(ctx, x, y, seg_w, seg_h, 2.75)
                    ctx.fill()
                    ctx.set_source_rgb(1.000, 0.839, 0.039)
                elif self._today_done or is_counted:
                    ctx.set_source_rgb(0.188, 0.820, 0.345)
                    _rounded_rect(ctx, x, y, seg_w, seg_h, 2.75)
                    ctx.fill()
                    ctx.set_source_rgba(0.75, 1.0, 0.82, 0.65)
                else:
                    ctx.set_source_rgba(0.220, 0.741, 0.973, 0.24)
                    _rounded_rect(ctx, x, y, seg_w, seg_h, 2.75)
                    ctx.fill()
                    ctx.set_source_rgb(0.220, 0.741, 0.973)
                ctx.set_line_width(1.2)
                _rounded_rect(
                    ctx, x + 0.5, y + 0.5, max(2.0, seg_w - 1.0), seg_h - 1.0, 2.4
                )
                ctx.stroke()
            elif is_counted:
                ctx.set_source_rgb(0.220, 0.741, 0.973)
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.75)
                ctx.fill()
            elif is_skipped:
                ctx.set_source_rgba(1.0, 1.0, 1.0, 0.05)
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.75)
                ctx.fill()
                ctx.set_source_rgba(1.000, 0.839, 0.039, 0.55)
                ctx.set_line_width(1.0)
                _rounded_rect(
                    ctx, x + 0.5, y + 0.5, max(2.0, seg_w - 1.0), seg_h - 1.0, 2.4
                )
                ctx.stroke()
            else:
                ctx.set_source_rgba(1.0, 1.0, 1.0, 0.13)
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.75)
                ctx.fill()

            if is_hov:
                ctx.set_source_rgba(1.0, 1.0, 1.0, 0.75 * self._label_alpha)
                ctx.set_line_width(1.1)
                _rounded_rect(
                    ctx, x + 0.5, y + 0.5, max(2.0, seg_w - 1.0), seg_h - 1.0, 2.4
                )
                ctx.stroke()

            if self._label_alpha > 0.01:
                a = self._label_alpha
                lift = (1.0 - a) * 2.5
                lbl_str = (
                    self._day_labels[i]
                    if (self._day_labels and len(self._day_labels) >= self._total)
                    else str(i + 1)
                )
                ctx.select_font_face(
                    "JetBrains Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD
                )
                ctx.set_font_size(8.5)
                ext = ctx.text_extents(lbl_str)
                tx = x + (seg_w - ext.width) / 2.0 - ext.x_bearing
                ty = y + seg_h + 10.5 + lift
                if is_hov:
                    ctx.set_source_rgba(0.961, 0.961, 0.969, a)
                elif is_cur:
                    if is_skipped and not self._today_done:
                        ctx.set_source_rgba(1.000, 0.839, 0.039, a)
                    elif self._today_done or is_counted:
                        ctx.set_source_rgba(0.188, 0.820, 0.345, a)
                    else:
                        ctx.set_source_rgba(0.220, 0.741, 0.973, a)
                elif is_skipped:
                    ctx.set_source_rgba(1.000, 0.839, 0.039, 0.75 * a)
                elif is_counted:
                    ctx.set_source_rgba(0.631, 0.631, 0.667, a)
                else:
                    ctx.set_source_rgba(0.443, 0.443, 0.478, a)
                ctx.move_to(tx, ty)
                ctx.show_text(lbl_str)

                # Second line: daily logged hours
                hrs_val = (
                    self._day_hours[i]
                    if (self._day_hours and i < len(self._day_hours))
                    else None
                )
                hrs_str = _format_day_slot_hours(hrs_val, is_skipped)
                ctx.set_font_size(8.5)
                hext = ctx.text_extents(hrs_str)
                hx = x + (seg_w - hext.width) / 2.0 - hext.x_bearing
                hy = ty + 11.0
                if is_hov:
                    ctx.set_source_rgba(0.220, 0.741, 0.973, a)
                elif is_cur and (self._today_done or is_counted):
                    ctx.set_source_rgba(0.188, 0.820, 0.345, a)
                elif is_cur:
                    ctx.set_source_rgba(0.961, 0.961, 0.969, a)
                elif is_counted and hrs_val and hrs_val > 0.0:
                    ctx.set_source_rgba(0.831, 0.831, 0.847, a)
                elif is_skipped:
                    ctx.set_source_rgba(1.000, 0.839, 0.039, 0.70 * a)
                else:
                    ctx.set_source_rgba(0.443, 0.443, 0.478, 0.85 * a)
                ctx.move_to(hx, hy)
                ctx.show_text(hrs_str)

        return False
