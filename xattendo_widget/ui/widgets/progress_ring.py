"""Animated Dynamic Island ProgressRing circular progress widget."""

import math
import time
from typing import Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk

from xattendo_widget.ui.animations import FrameTicker, approach_exp, clamp01, ease_out_cubic

_STATE_COLORS = {
    "active": (0.220, 0.741, 0.973),  # #38BDF8 Apple Dynamic Cyan
    "done": (0.188, 0.820, 0.345),  # #30D158 Apple Dynamic Green
    "locked": (1.000, 0.839, 0.039),  # #FFD60A Apple Amber Gold
    "off": (0.992, 0.902, 0.541),  # #FDE68A Soft Gold
    "alert": (1.000, 0.271, 0.227),  # #FF453A Apple Red
    "alert_bright": (1.000, 1.000, 1.000),  # #FFFFFF
}


class ProgressRing(Gtk.DrawingArea):
    """Animated Dynamic Island circular progress ring with breathing dot, sync orbit, and burst."""

    def __init__(self, size: int = 16) -> None:
        super().__init__()
        self._size = size
        self._fraction = 0.0
        self._display_fraction = 0.0
        self._has_initial_state = False
        self._state = "active"
        self._syncing = False
        self._hovered = False
        self._hover_glow = 0.0
        self._sync_angle = 0.0
        self._breath_phase = 0.0
        self._burst_start: Optional[float] = None
        self._burst_color: Tuple[float, float, float] = _STATE_COLORS["active"]
        self._done_anim = 0.0

        self._ticker = FrameTicker(self._on_anim_frame, interval_ms=33)
        self.set_size_request(size, size)
        self.connect("draw", self._on_draw)
        self.connect("map", lambda *_: self._ensure_ticker())
        self.connect("unmap", lambda *_: self._ticker.stop())
        self.connect("destroy", lambda *_: self._ticker.stop())

    def _needs_animation(self) -> bool:
        if not self.get_mapped():
            return False
        if self._state == "active":
            return True
        if self._syncing:
            return True
        if self._burst_start is not None:
            return True
        if abs(self._display_fraction - self._fraction) > 0.002:
            return True
        target_hover = 1.0 if self._hovered else 0.0
        if abs(self._hover_glow - target_hover) > 0.01:
            return True
        if self._state == "done" and self._done_anim < 0.995:
            return True
        return False

    def _ensure_ticker(self) -> None:
        if self._needs_animation():
            self._ticker.start()

    def set_state(self, fraction: float, state: str) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        norm_state = (
            state
            if state in ("active", "locked", "done", "off", "alert", "alert_bright")
            else "active"
        )
        prev_state = self._state
        changed = norm_state != self._state or abs(clamped - self._fraction) >= 0.005
        self._fraction = clamped
        self._state = norm_state
        if not self._has_initial_state:
            self._has_initial_state = True
            self._display_fraction = clamped
            self._done_anim = 1.0 if norm_state == "done" else 0.0
        elif norm_state == "done" and prev_state != "done":
            self._done_anim = 0.0
            self.trigger_burst("done")
        if changed:
            self.queue_draw()
            self._ensure_ticker()

    def set_syncing(self, syncing: bool) -> None:
        val = bool(syncing)
        if val != self._syncing:
            self._syncing = val
            self.queue_draw()
            self._ensure_ticker()

    def set_hovered(self, hovered: bool) -> None:
        val = bool(hovered)
        if val != self._hovered:
            self._hovered = val
            self._ensure_ticker()

    def trigger_burst(self, kind: str = "active") -> None:
        self._burst_start = time.monotonic()
        self._burst_color = _STATE_COLORS.get(kind, _STATE_COLORS["active"])
        self.queue_draw()
        self._ensure_ticker()

    def _on_anim_frame(self, dt: float) -> bool:
        self._display_fraction = approach_exp(
            self._display_fraction, self._fraction, 9.0, dt
        )
        if abs(self._display_fraction - self._fraction) < 0.002:
            self._display_fraction = self._fraction

        target_hover = 1.0 if self._hovered else 0.0
        self._hover_glow = approach_exp(self._hover_glow, target_hover, 12.0, dt)
        if abs(self._hover_glow - target_hover) < 0.01:
            self._hover_glow = target_hover

        if self._state == "active":
            self._breath_phase = (self._breath_phase + dt * 2.3) % (2.0 * math.pi)
        if self._syncing:
            self._sync_angle = (self._sync_angle + dt * 5.2) % (2.0 * math.pi)
        if self._state == "done" and self._done_anim < 1.0:
            self._done_anim = min(1.0, self._done_anim + dt * 3.4)
        if self._burst_start is not None:
            if (time.monotonic() - self._burst_start) >= 0.65:
                self._burst_start = None

        self.queue_draw()
        return self._needs_animation()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        dim = min(w, h)
        if dim <= 2:
            return False

        cx = w / 2.0
        cy = h / 2.0
        stroke_w = max(1.8, dim * 0.13)
        radius = (dim / 2.0) - stroke_w

        ctx.set_antialias(cairo.ANTIALIAS_BEST)

        # Optional expanding Dynamic Island burst halo
        if self._burst_start is not None:
            bp = clamp01((time.monotonic() - self._burst_start) / 0.65)
            br, bg, bb = self._burst_color
            alpha = (1.0 - bp) * 0.45
            ctx.set_source_rgba(br, bg, bb, alpha)
            ctx.set_line_width(max(1.0, stroke_w * (1.2 - 0.6 * bp)))
            ctx.arc(cx, cy, radius * (0.72 + 0.36 * ease_out_cubic(bp)), 0, 2.0 * math.pi)
            ctx.stroke()

        # Subtle obsidian track circle
        track_alpha = 0.38 if self._state == "alert_bright" else 0.18
        ctx.set_source_rgba(1.0, 1.0, 1.0, track_alpha)
        ctx.set_line_width(stroke_w)
        ctx.arc(cx, cy, radius, 0, 2.0 * math.pi)
        ctx.stroke()

        if self._state == "done":
            r, g, b = _STATE_COLORS["done"]
            # Soft emerald glow halo
            ctx.set_source_rgba(r, g, b, 0.22 + 0.12 * self._hover_glow)
            ctx.set_line_width(stroke_w * 2.1)
            ctx.arc(cx, cy, radius, 0, 2.0 * math.pi)
            ctx.stroke()

            ctx.set_source_rgb(r, g, b)
            ctx.set_line_width(stroke_w)
            ctx.arc(cx, cy, radius, 0, 2.0 * math.pi)
            ctx.stroke()

            # Animated checkmark draw-in
            prog = ease_out_cubic(self._done_anim)
            p0 = (cx - radius * 0.42, cy + radius * 0.02)
            p1 = (cx - radius * 0.10, cy + radius * 0.36)
            p2 = (cx + radius * 0.46, cy - radius * 0.32)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.set_line_width(max(1.6, dim * 0.12))
            ctx.move_to(*p0)
            if prog < 0.45:
                t1 = prog / 0.45
                ctx.line_to(p0[0] + (p1[0] - p0[0]) * t1, p0[1] + (p1[1] - p0[1]) * t1)
            else:
                t2 = (prog - 0.45) / 0.55
                ctx.line_to(*p1)
                ctx.line_to(p1[0] + (p2[0] - p1[0]) * t2, p1[1] + (p2[1] - p1[1]) * t2)
            ctx.stroke()
            return False

        r, g, b = _STATE_COLORS.get(self._state, _STATE_COLORS["active"])

        # Progress arc starting at 12 o'clock (-pi/2)
        arc_frac = max(0.03, self._display_fraction)
        start_angle = -math.pi / 2.0
        end_angle = start_angle + arc_frac * 2.0 * math.pi

        if self._hover_glow > 0.01:
            ctx.set_source_rgba(r, g, b, 0.25 * self._hover_glow)
            ctx.set_line_width(stroke_w * 2.2)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.arc(cx, cy, radius, start_angle, end_angle)
            ctx.stroke()

        ctx.set_source_rgb(r, g, b)
        ctx.set_line_width(stroke_w)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(cx, cy, radius, start_angle, end_angle)
        ctx.stroke()

        # Orbiting specular shimmer arc while syncing
        if self._syncing:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.82)
            ctx.set_line_width(max(1.4, stroke_w * 0.9))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.arc(cx, cy, radius, self._sync_angle, self._sync_angle + 0.95)
            ctx.stroke()

        # Center dot with alive breathing halo when active
        dot_r = max(1.8, dim * 0.14)
        if self._state == "active":
            breath = 0.5 + 0.5 * math.sin(self._breath_phase)
            ctx.set_source_rgba(r, g, b, 0.14 + 0.24 * breath)
            ctx.arc(cx, cy, dot_r * (1.45 + 0.45 * breath), 0, 2.0 * math.pi)
            ctx.fill()

        ctx.set_source_rgb(r, g, b)
        ctx.arc(cx, cy, dot_r, 0, 2.0 * math.pi)
        ctx.fill()
        return False
