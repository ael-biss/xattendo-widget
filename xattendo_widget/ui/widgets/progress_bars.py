"""Animated Dynamic Island HoverProgressBar and GoalPlanProgressBar custom widgets."""

import math

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk

from xattendo_widget.ui.animations import FrameTicker, approach_exp
from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect


class HoverProgressBar(Gtk.DrawingArea):
    """Slim rounded Dynamic Island progress bar with eased fills and elastic hover tip knob."""

    def __init__(self) -> None:
        super().__init__()
        self._fraction: float = 0.0
        self._display_fraction: float = 0.0
        self._has_initial: bool = False
        self._complete: bool = False
        self._off_day: bool = False
        self._hovered: bool = False
        self._hover_anim: float = 0.0
        self._peek_alpha: float = 0.0
        self._ticker = FrameTicker(self._on_anim_frame, interval_ms=16)
        self.set_size_request(-1, 14)
        self.connect("draw", self._on_draw)
        self.connect("map", lambda *_: self._ensure_ticker())
        self.connect("unmap", lambda *_: self._ticker.stop())
        self.connect("destroy", lambda *_: self._ticker.stop())

    def _needs_animation(self) -> bool:
        if not self.get_mapped():
            return False
        target_hover = 1.0 if self._hovered else 0.0
        return (
            abs(self._display_fraction - self._fraction) > 0.002
            or abs(self._hover_anim - target_hover) > 0.01
        )

    def _ensure_ticker(self) -> None:
        if self._needs_animation():
            self._ticker.start()

    def animate_from_zero(self) -> None:
        """Reset displayed fill slightly behind target for a crisp Dynamic Island sweep-in."""
        if self._fraction > 0.02:
            self._display_fraction = max(0.0, self._fraction * 0.25)
            self.queue_draw()
            self._ensure_ticker()

    def set_fraction(self, fraction: float) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        if not self._has_initial:
            self._has_initial = True
            self._fraction = clamped
            self._display_fraction = clamped
            self.queue_draw()
            return
        if abs(clamped - self._fraction) >= 0.002:
            self._fraction = clamped
            self.queue_draw()
            self._ensure_ticker()

    def set_state(
        self, fraction: float, complete: bool = False, off_day: bool = False
    ) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        comp = bool(complete)
        off = bool(off_day)
        if not self._has_initial:
            self._has_initial = True
            self._fraction = clamped
            self._display_fraction = clamped
            self._complete = comp
            self._off_day = off
            self.queue_draw()
            return
        if (
            abs(clamped - self._fraction) >= 0.002
            or comp != self._complete
            or off != self._off_day
        ):
            self._fraction = clamped
            self._complete = comp
            self._off_day = off
            self.queue_draw()
            self._ensure_ticker()

    def set_hovered(self, hovered: bool) -> None:
        val = bool(hovered)
        if val != self._hovered:
            self._hovered = val
            if not self.get_mapped():
                self._hover_anim = 1.0 if val else 0.0
            self.queue_draw()
            self._ensure_ticker()

    def set_peek_alpha(self, alpha: float) -> None:
        clamped = max(0.0, min(1.0, float(alpha)))
        if abs(clamped - self._peek_alpha) >= 0.005:
            self._peek_alpha = clamped
            self.queue_draw()

    def _on_anim_frame(self, dt: float) -> bool:
        self._display_fraction = approach_exp(
            self._display_fraction, self._fraction, 11.0, dt
        )
        if abs(self._display_fraction - self._fraction) < 0.002:
            self._display_fraction = self._fraction

        target_hover = 1.0 if self._hovered else 0.0
        self._hover_anim = approach_exp(self._hover_anim, target_hover, 15.0, dt)
        if abs(self._hover_anim - target_hover) < 0.01:
            self._hover_anim = target_hover

        self.queue_draw()
        return self._needs_animation()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 8 or h <= 4:
            return False

        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        bar_h = 6.0
        y = (h - bar_h) / 2.0
        r = bar_h / 2.0

        # Obsidian translucent trough
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.11)
        _rounded_rect(ctx, 0.0, y, w, bar_h, r)
        ctx.fill()

        if self._off_day:
            s_rgb = (0.961, 0.620, 0.043)  # #F59E0B
            ar, ag, ab = (1.000, 0.839, 0.039)  # #FFD60A
            cr, cg, cb = (0.996, 0.965, 0.800)
        elif self._complete:
            s_rgb = (0.133, 0.690, 0.302)  # #22B04D
            ar, ag, ab = (0.188, 0.820, 0.345)  # #30D158
            cr, cg, cb = (0.878, 0.996, 0.914)
        else:
            s_rgb = (0.039, 0.518, 1.000)  # #0A84FF
            ar, ag, ab = (0.220, 0.741, 0.973)  # #38BDF8
            cr, cg, cb = (0.878, 0.965, 1.000)

        frac = max(0.0, min(1.0, self._display_fraction))
        if frac > 0.0:
            fill_w = max(bar_h, min(w, w * frac))
            grad = cairo.LinearGradient(0.0, y, fill_w, y)
            grad.add_color_stop_rgb(0.0, *s_rgb)
            grad.add_color_stop_rgb(1.0, ar, ag, ab)
            ctx.set_source(grad)
            _rounded_rect(ctx, 0.0, y, fill_w, bar_h, r)
            ctx.fill()

        knob_alpha = max(self._hover_anim, self._peek_alpha)
        if knob_alpha > 0.01:
            kx = max(6.0, min(w - 6.0, w * frac))
            ky = h / 2.0
            ctx.set_source_rgba(ar, ag, ab, 0.28 * knob_alpha)
            ctx.arc(kx, ky, 5.5 + 1.8 * knob_alpha, 0.0, 2.0 * math.pi)
            ctx.fill()

            ctx.set_source_rgba(ar, ag, ab, knob_alpha)
            ctx.arc(kx, ky, 4.0 + 1.1 * knob_alpha, 0.0, 2.0 * math.pi)
            ctx.fill()

            ctx.set_source_rgba(cr, cg, cb, knob_alpha)
            ctx.arc(kx, ky, 2.1 + 0.8 * knob_alpha, 0.0, 2.0 * math.pi)
            ctx.fill()

        return False


class GoalPlanProgressBar(Gtk.DrawingArea):
    """Dual-segment Dynamic Island bar showing achieved progress (cyan) + planned remaining."""

    def __init__(self) -> None:
        super().__init__()
        self._achieved_frac: float = 0.0
        self._planned_frac: float = 0.0
        self._disp_achieved: float = 0.0
        self._disp_planned: float = 0.0
        self._has_initial: bool = False
        self._is_shortfall: bool = False
        self._ticker = FrameTicker(self._on_anim_frame, interval_ms=16)
        self.set_size_request(-1, 10)
        self.connect("draw", self._on_draw)
        self.connect("map", lambda *_: self._ensure_ticker())
        self.connect("unmap", lambda *_: self._ticker.stop())
        self.connect("destroy", lambda *_: self._ticker.stop())

    def _needs_animation(self) -> bool:
        return self.get_mapped() and (
            abs(self._disp_achieved - self._achieved_frac) > 0.002
            or abs(self._disp_planned - self._planned_frac) > 0.002
        )

    def _ensure_ticker(self) -> None:
        if self._needs_animation():
            self._ticker.start()

    def set_fractions(
        self,
        achieved_frac: float,
        planned_frac: float,
        is_shortfall: bool = False,
    ) -> None:
        ach = max(0.0, min(1.0, float(achieved_frac)))
        pln = max(ach, max(0.0, min(1.0, float(planned_frac))))
        short = bool(is_shortfall)
        if not self._has_initial:
            self._has_initial = True
            self._achieved_frac = ach
            self._planned_frac = pln
            self._disp_achieved = ach
            self._disp_planned = pln
            self._is_shortfall = short
            self.queue_draw()
            return
        if (
            abs(ach - self._achieved_frac) >= 0.002
            or abs(pln - self._planned_frac) >= 0.002
            or short != self._is_shortfall
        ):
            self._achieved_frac = ach
            self._planned_frac = pln
            self._is_shortfall = short
            self.queue_draw()
            self._ensure_ticker()

    def _on_anim_frame(self, dt: float) -> bool:
        self._disp_achieved = approach_exp(
            self._disp_achieved, self._achieved_frac, 11.0, dt
        )
        self._disp_planned = approach_exp(
            self._disp_planned, self._planned_frac, 11.0, dt
        )
        if abs(self._disp_achieved - self._achieved_frac) < 0.002:
            self._disp_achieved = self._achieved_frac
        if abs(self._disp_planned - self._planned_frac) < 0.002:
            self._disp_planned = self._planned_frac
        self.queue_draw()
        return self._needs_animation()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 8 or h <= 4:
            return False

        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        bar_h = 7.0
        y = (h - bar_h) / 2.0
        r = bar_h / 2.0

        # Obsidian trough
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.10)
        _rounded_rect(ctx, 0.0, y, w, bar_h, r)
        ctx.fill()

        # Segment 2: Planned total
        if self._disp_planned > 0.0:
            pw = max(bar_h, min(w, w * self._disp_planned))
            if self._is_shortfall:
                ctx.set_source_rgba(1.000, 0.271, 0.227, 0.45)
            else:
                ctx.set_source_rgba(0.220, 0.741, 0.973, 0.34)
            _rounded_rect(ctx, 0.0, y, pw, bar_h, r)
            ctx.fill()

        # Segment 1: Achieved (vibrant Apple blue -> cyan gradient)
        if self._disp_achieved > 0.0:
            aw = max(bar_h, min(w, w * self._disp_achieved))
            grad = cairo.LinearGradient(0.0, y, aw, y)
            grad.add_color_stop_rgb(0.0, 0.039, 0.518, 1.000)
            grad.add_color_stop_rgb(1.0, 0.220, 0.741, 0.973)
            ctx.set_source(grad)
            _rounded_rect(ctx, 0.0, y, aw, bar_h, r)
            ctx.fill()

        return False
