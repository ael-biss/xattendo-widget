"""HoverProgressBar and GoalPlanProgressBar custom widgets."""

import math
from typing import Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect


class HoverProgressBar(Gtk.DrawingArea):
    """Slim rounded progress bar that reveals a glowing circular tip knob on hover."""

    def __init__(self) -> None:
        super().__init__()
        self._fraction: float = 0.0
        self._complete: bool = False
        self._off_day: bool = False
        self._hovered: bool = False
        self._peek_alpha: float = 0.0
        self.set_size_request(-1, 14)
        self.connect("draw", self._on_draw)

    def set_fraction(self, fraction: float) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        if abs(clamped - self._fraction) >= 0.002:
            self._fraction = clamped
            self.queue_draw()

    def set_state(
        self, fraction: float, complete: bool = False, off_day: bool = False
    ) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        comp = bool(complete)
        off = bool(off_day)
        if (
            abs(clamped - self._fraction) >= 0.002
            or comp != self._complete
            or off != self._off_day
        ):
            self._fraction = clamped
            self._complete = comp
            self._off_day = off
            self.queue_draw()

    def set_hovered(self, hovered: bool) -> None:
        val = bool(hovered)
        if val != self._hovered:
            self._hovered = val
            self.queue_draw()

    def set_peek_alpha(self, alpha: float) -> None:
        clamped = max(0.0, min(1.0, float(alpha)))
        if abs(clamped - self._peek_alpha) >= 0.005:
            self._peek_alpha = clamped
            self.queue_draw()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 8 or h <= 4:
            return False

        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        bar_h = 6.0
        y = (h - bar_h) / 2.0
        r = bar_h / 2.0

        # Trough (#223049)
        ctx.set_source_rgb(0.133, 0.188, 0.286)
        _rounded_rect(ctx, 0.0, y, w, bar_h, r)
        ctx.fill()

        if self._off_day:
            ar, ag, ab = (0.984, 0.847, 0.463)  # #FBD876
            cr, cg, cb = (0.996, 0.953, 0.780)  # #FEF3C7
        elif self._complete:
            ar, ag, ab = (0.239, 0.573, 0.408)  # #3D9268
            cr, cg, cb = (0.925, 0.992, 0.961)  # #ECFDF5
        else:
            ar, ag, ab = (0.310, 0.702, 1.000)  # #4FB3FF
            cr, cg, cb = (0.878, 0.949, 0.996)  # #E0F2FE

        frac = max(0.0, min(1.0, self._fraction))
        if frac > 0.0:
            fill_w = max(bar_h, min(w, w * frac))
            ctx.set_source_rgb(ar, ag, ab)
            _rounded_rect(ctx, 0.0, y, fill_w, bar_h, r)
            ctx.fill()

        knob_alpha = 1.0 if self._hovered else self._peek_alpha
        if knob_alpha > 0.01:
            kx = max(6.0, min(w - 6.0, w * frac))
            ky = h / 2.0
            ctx.set_source_rgba(ar, ag, ab, 0.22 * knob_alpha)
            ctx.arc(kx, ky, 5.5 + 1.5 * knob_alpha, 0.0, 2.0 * math.pi)
            ctx.fill()

            ctx.set_source_rgba(ar, ag, ab, knob_alpha)
            ctx.arc(kx, ky, 4.2 + 1.0 * knob_alpha, 0.0, 2.0 * math.pi)
            ctx.fill()

            ctx.set_source_rgba(cr, cg, cb, knob_alpha)
            ctx.arc(kx, ky, 2.2 + 0.8 * knob_alpha, 0.0, 2.0 * math.pi)
            ctx.fill()

        return False


class GoalPlanProgressBar(Gtk.DrawingArea):
    """Dual-segment horizontal bar showing achieved progress (cyan) + planned remaining (muted blue or crimson)."""

    def __init__(self) -> None:
        super().__init__()
        self._achieved_frac: float = 0.0
        self._planned_frac: float = 0.0
        self._is_shortfall: bool = False
        self.set_size_request(-1, 10)
        self.connect("draw", self._on_draw)

    def set_fractions(
        self,
        achieved_frac: float,
        planned_frac: float,
        is_shortfall: bool = False,
    ) -> None:
        ach = max(0.0, min(1.0, float(achieved_frac)))
        pln = max(ach, max(0.0, min(1.0, float(planned_frac))))
        short = bool(is_shortfall)
        if (
            abs(ach - self._achieved_frac) >= 0.002
            or abs(pln - self._planned_frac) >= 0.002
            or short != self._is_shortfall
        ):
            self._achieved_frac = ach
            self._planned_frac = pln
            self._is_shortfall = short
            self.queue_draw()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 8 or h <= 4:
            return False

        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        bar_h = 7.0
        y = (h - bar_h) / 2.0
        r = bar_h / 2.0

        # Trough (#1E2A40)
        ctx.set_source_rgb(0.118, 0.165, 0.251)
        _rounded_rect(ctx, 0.0, y, w, bar_h, r)
        ctx.fill()

        # Segment 2: Planned total (soft steel-blue or muted crimson on shortfall)
        if self._planned_frac > 0.0:
            pw = max(bar_h, min(w, w * self._planned_frac))
            if self._is_shortfall:
                ctx.set_source_rgba(0.937, 0.267, 0.267, 0.45)
            else:
                ctx.set_source_rgba(0.310, 0.702, 1.000, 0.35)
            _rounded_rect(ctx, 0.0, y, pw, bar_h, r)
            ctx.fill()

        # Segment 1: Achieved (bright cyan #4FB3FF)
        if self._achieved_frac > 0.0:
            aw = max(bar_h, min(w, w * self._achieved_frac))
            ctx.set_source_rgb(0.310, 0.702, 1.000)
            _rounded_rect(ctx, 0.0, y, aw, bar_h, r)
            ctx.fill()

        return False
