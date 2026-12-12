"""Cairo-rendered circular progress ring, daily activity timeline, and 7-day bar widgets."""

import datetime
import math
import os
from typing import Callable, Iterable, List, Optional, Set, Tuple

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gdk, GdkPixbuf, Gtk

try:
    gi.require_version('Rsvg', '2.0')
    from gi.repository import Rsvg
except (ImportError, ValueError):
    Rsvg = None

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
    PIN_ICON_PATH,
    RELOAD_ICON_PATH,
)
from xattendo_widget.core.calculator import campus_now, campus_zone
from xattendo_widget.models import normalize_hex_color, parse_hex_color


class HeaderIcon(Gtk.DrawingArea):
    """Crisp SVG-backed (or Cairo-fallback) header icon ('pin', 'refresh', 'update', 'external_link')."""

    def __init__(self, icon_name: str, size: int = 15) -> None:
        super().__init__()
        self._icon_name = icon_name
        self._size = size
        self._active = False
        self._rsvg_handle = self._load_rsvg_handle(icon_name)
        self._svg_pixbuf: Optional[GdkPixbuf.Pixbuf] = self._load_svg_pixbuf(icon_name, size)
        self.set_size_request(size, size)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.CENTER)
        self.connect('draw', self._on_draw)

    @staticmethod
    def _icon_svg_path(icon_name: str) -> Optional[str]:
        if icon_name == 'pin':
            return PIN_ICON_PATH
        if icon_name == 'refresh':
            return RELOAD_ICON_PATH
        return None

    @classmethod
    def _load_rsvg_handle(cls, icon_name: str):
        path = cls._icon_svg_path(icon_name)
        if Rsvg is not None and path and os.path.exists(path):
            try:
                return Rsvg.Handle.new_from_file(path)
            except Exception:
                return None
        return None

    @classmethod
    def _load_svg_pixbuf(cls, icon_name: str, size: int) -> Optional[GdkPixbuf.Pixbuf]:
        path = cls._icon_svg_path(icon_name)
        if path and os.path.exists(path):
            try:
                hi_size = max(48, int(size) * 4)
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, hi_size, hi_size, True)
            except Exception:
                return None
        return None

    def set_active(self, active: bool) -> None:
        val = bool(active)
        if val != self._active:
            self._active = val
            self.queue_draw()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        dim = min(w, h)
        if dim <= 2:
            return False

        target = min(float(self._size), dim)
        x0 = (w - target) / 2.0
        y0 = (h - target) / 2.0
        alpha = 1.0 if (self._icon_name != 'pin' or self._active) else 0.62

        if self._rsvg_handle is not None:
            ctx.save()
            rect = Rsvg.Rectangle()
            rect.x = x0
            rect.y = y0
            rect.width = target
            rect.height = target
            if alpha < 0.999:
                ctx.push_group()
                self._rsvg_handle.render_document(ctx, rect)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(alpha)
            else:
                self._rsvg_handle.render_document(ctx, rect)
            ctx.restore()
            return False

        if self._svg_pixbuf is not None:
            pw = float(self._svg_pixbuf.get_width())
            ph = float(self._svg_pixbuf.get_height())
            if pw > 0 and ph > 0:
                ctx.save()
                ctx.translate(w / 2.0, h / 2.0)
                scale = min(target / pw, target / ph)
                ctx.scale(scale, scale)
                Gdk.cairo_set_source_pixbuf(ctx, self._svg_pixbuf, -pw / 2.0, -ph / 2.0)
                ctx.get_source().set_filter(cairo.FILTER_BEST)
                ctx.paint_with_alpha(alpha)
                ctx.restore()
                return False

        rgba = self.get_style_context().get_color(self.get_state_flags())
        ctx.set_source_rgba(rgba.red, rgba.green, rgba.blue, rgba.alpha)
        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)

        cx = w / 2.0
        cy = h / 2.0
        s = dim / 16.0

        if self._icon_name == 'pin':
            ctx.save()
            ctx.translate(cx, cy)
            if not self._active:
                ctx.rotate(math.pi / 4.0)
            ctx.set_line_width(max(1.3, 1.5 * s))

            # Top cap + body + base flange
            ctx.move_to(-3.0 * s, -5.5 * s)
            ctx.line_to(3.0 * s, -5.5 * s)
            ctx.line_to(2.3 * s, -3.5 * s)
            ctx.line_to(2.3 * s, 0.2 * s)
            ctx.line_to(4.2 * s, 2.0 * s)
            ctx.line_to(-4.2 * s, 2.0 * s)
            ctx.line_to(-2.3 * s, 0.2 * s)
            ctx.line_to(-2.3 * s, -3.5 * s)
            ctx.close_path()
            if self._active:
                ctx.fill_preserve()
            ctx.stroke()

            # Needle
            ctx.move_to(0.0, 2.0 * s)
            ctx.line_to(0.0, 6.2 * s)
            ctx.stroke()
            ctx.restore()
            return False

        if self._icon_name == 'update':
            # Upward arrow inside a subtle circle
            r = 6.2 * s
            ctx.set_line_width(max(1.3, 1.4 * s))
            ctx.arc(cx, cy, r, 0.0, 2.0 * math.pi)
            ctx.stroke()

            ctx.move_to(cx, cy + 3.0 * s)
            ctx.line_to(cx, cy - 3.0 * s)
            ctx.stroke()

            ctx.move_to(cx - 2.6 * s, cy - 0.6 * s)
            ctx.line_to(cx, cy - 3.2 * s)
            ctx.line_to(cx + 2.6 * s, cy - 0.6 * s)
            ctx.stroke()
            return False

        if self._icon_name == 'lock':
            ctx.set_line_width(max(1.2, 1.4 * s))
            # Shackle arch
            ctx.arc(cx, cy - 1.6 * s, 2.6 * s, math.pi, 0.0)
            ctx.stroke()
            ctx.move_to(cx - 2.6 * s, cy - 1.6 * s)
            ctx.line_to(cx - 2.6 * s, cy - 0.2 * s)
            ctx.move_to(cx + 2.6 * s, cy - 1.6 * s)
            ctx.line_to(cx + 2.6 * s, cy - 0.2 * s)
            ctx.stroke()
            # Rounded body
            _rounded_rect(ctx, cx - 4.2 * s, cy - 0.3 * s, 8.4 * s, 6.2 * s, 1.4 * s)
            ctx.stroke()
            return False

        if self._icon_name == 'external_link':
            ctx.set_line_width(max(1.3, 1.5 * s))
            # Open square (bottom-left)
            ctx.move_to(cx + 1.0 * s, cy - 4.8 * s)
            ctx.line_to(cx - 3.8 * s, cy - 4.8 * s)
            ctx.arc_negative(cx - 3.8 * s, cy - 3.3 * s, 1.5 * s, -math.pi / 2.0, math.pi)
            ctx.line_to(cx - 5.3 * s, cy + 3.8 * s)
            ctx.arc_negative(cx - 3.8 * s, cy + 3.8 * s, 1.5 * s, math.pi, math.pi / 2.0)
            ctx.line_to(cx + 3.3 * s, cy + 5.3 * s)
            ctx.arc_negative(cx + 3.3 * s, cy + 3.8 * s, 1.5 * s, math.pi / 2.0, 0.0)
            ctx.line_to(cx + 4.8 * s, cy - 1.0 * s)
            ctx.stroke()

            # Top-right arrow corner
            ctx.move_to(cx + 1.5 * s, cy - 5.3 * s)
            ctx.line_to(cx + 5.3 * s, cy - 5.3 * s)
            ctx.line_to(cx + 5.3 * s, cy - 1.5 * s)
            ctx.stroke()

            # Diagonal shaft
            ctx.move_to(cx - 0.5 * s, cy + 0.5 * s)
            ctx.line_to(cx + 5.3 * s, cy - 5.3 * s)
            ctx.stroke()
            return False

        # 'refresh' clockwise circular arrow (Lucide rotate-cw style)
        r = 5.2 * s
        ctx.set_line_width(max(1.3, 1.5 * s))
        start_a = 0.12 * math.pi
        end_a = 1.75 * math.pi
        ctx.arc(cx, cy, r, start_a, end_a)
        ctx.stroke()

        ex = cx + r * math.cos(end_a)
        ey = cy + r * math.sin(end_a)
        ctx.move_to(ex, ey - 3.0 * s)
        ctx.line_to(ex, ey)
        ctx.line_to(ex - 3.0 * s, ey)
        ctx.stroke()
        return False


class ProgressRing(Gtk.DrawingArea):
    """Crisp circular progress indicator with center dot (or emerald check when done)."""

    def __init__(self, size: int = 16) -> None:
        super().__init__()
        self._size = size
        self._fraction = 0.0
        self._state = 'active'  # 'active' | 'locked' | 'done'
        self.set_size_request(size, size)
        self.connect('draw', self._on_draw)

    def set_state(self, fraction: float, state: str) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        norm_state = state if state in ('active', 'locked', 'done', 'off', 'alert', 'alert_bright') else 'active'
        if norm_state != self._state or abs(clamped - self._fraction) >= 0.005:
            self._fraction = clamped
            self._state = norm_state
            self.queue_draw()

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = self.get_allocated_width()
        h = self.get_allocated_height()
        dim = min(w, h)
        if dim <= 2:
            return False

        cx = w / 2.0
        cy = h / 2.0
        stroke_w = max(1.8, dim * 0.13)
        radius = (dim / 2.0) - stroke_w

        ctx.set_antialias(cairo.ANTIALIAS_BEST)

        # Track circle
        track_alpha = 0.35 if self._state == 'alert_bright' else 0.22
        ctx.set_source_rgba(0.910, 0.933, 0.973, track_alpha)
        ctx.set_line_width(stroke_w)
        ctx.arc(cx, cy, radius, 0, 2.0 * math.pi)
        ctx.stroke()

        if self._state == 'done':
            # Full mint/emerald green ring + checkmark (#ACF0C9)
            ctx.set_source_rgb(0.675, 0.941, 0.788)  # #ACF0C9
            ctx.set_line_width(stroke_w)
            ctx.arc(cx, cy, radius, 0, 2.0 * math.pi)
            ctx.stroke()

            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.set_line_width(max(1.6, dim * 0.12))
            ctx.move_to(cx - radius * 0.42, cy + radius * 0.02)
            ctx.line_to(cx - radius * 0.10, cy + radius * 0.36)
            ctx.line_to(cx + radius * 0.46, cy - radius * 0.32)
            ctx.stroke()
            return False

        # Active (#4FB3FF), Locked (#FBD876), Off (#DEEAAA), Alert (#ef4444 / #ffffff)
        if self._state == 'alert_bright':
            r, g, b = (1.0, 1.0, 1.0)
        elif self._state == 'alert':
            r, g, b = (0.937, 0.267, 0.267)
        elif self._state == 'locked':
            r, g, b = (0.984, 0.847, 0.463)  # #FBD876
        elif self._state == 'off':
            r, g, b = (0.871, 0.918, 0.667)  # #DEEAAA
        else:
            r, g, b = (0.310, 0.702, 1.000)  # #4FB3FF

        # Progress arc starting at 12 o'clock (-pi/2)
        arc_frac = max(0.03, self._fraction)
        start_angle = -math.pi / 2.0
        end_angle = start_angle + arc_frac * 2.0 * math.pi
        ctx.set_source_rgb(r, g, b)
        ctx.set_line_width(stroke_w)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(cx, cy, radius, start_angle, end_angle)
        ctx.stroke()

        # Center dot
        ctx.arc(cx, cy, max(1.8, dim * 0.14), 0, 2.0 * math.pi)
        ctx.fill()
        return False


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w / 2.0, h / 2.0)
    if r <= 0 or w <= 0 or h <= 0:
        return
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2.0, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2.0)
    ctx.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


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
        self.connect('draw', self._on_draw)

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
        if self._eta_ts is not None and self._win_start <= self._eta_ts <= self._win_end:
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
        ctx.select_font_face('JetBrains Mono', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(10.0)
        ctx.set_source_rgb(0.604, 0.663, 0.753)

        for idx in range(4):
            frac = idx / 3.0
            tick_ts = self._win_start + frac * span
            label = campus_now(datetime.datetime.fromtimestamp(tick_ts, zone)).strftime('%H:%M')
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
        self.connect('draw', self._on_draw)

    def set_fraction(self, fraction: float) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        if abs(clamped - self._fraction) >= 0.002:
            self._fraction = clamped
            self.queue_draw()

    def set_state(self, fraction: float, complete: bool = False, off_day: bool = False) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        comp = bool(complete)
        off = bool(off_day)
        if abs(clamped - self._fraction) >= 0.002 or comp != self._complete or off != self._off_day:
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
        self.connect('draw', self._on_draw)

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
        self.connect('draw', self._on_draw)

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

        ctx.select_font_face('JetBrains Mono', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(9.0)

        for i in range(self._total):
            x = i * (seg_w + gap)
            is_cur = (i == cur_idx)
            is_counted = (i < self._counted)
            is_skipped = (i in self._skipped_indices)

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
                _rounded_rect(ctx, x + 0.5, y + 0.5, max(2.0, seg_w - 1.0), seg_h - 1.0, 2.2)
                ctx.stroke()
            elif is_counted:
                ctx.set_source_rgb(0.310, 0.702, 1.000)  # #4FB3FF
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                ctx.fill()
            elif is_skipped:
                ctx.set_source_rgb(0.098, 0.133, 0.204)
                _rounded_rect(ctx, x, y, seg_w, seg_h, 2.5)
                ctx.fill()
                ctx.set_source_rgba(0.984, 0.847, 0.463, 0.55)  # #FBD876 off-day outline
                ctx.set_line_width(1.0)
                _rounded_rect(ctx, x + 0.5, y + 0.5, max(2.0, seg_w - 1.0), seg_h - 1.0, 2.2)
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


class CircularAvatar(Gtk.DrawingArea):
    """Circular avatar widget with high-quality center-crop scaling and initials fallback."""

    def __init__(self, image_path: str, size: int = 40, fallback_initials: str = 'AE') -> None:
        super().__init__()
        self._size = max(16, int(size))
        self._fallback_initials = fallback_initials
        self._pixbuf: Optional[GdkPixbuf.Pixbuf] = None
        if image_path and os.path.exists(image_path):
            try:
                self._pixbuf = GdkPixbuf.Pixbuf.new_from_file(image_path)
            except Exception:
                self._pixbuf = None
        self.set_size_request(self._size, self._size)
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)
        self.connect('draw', self._on_draw)

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        dim = min(w, h)
        if dim <= 2:
            return False

        cx = w / 2.0
        cy = h / 2.0
        r = (dim / 2.0) - 1.0
        ctx.set_antialias(cairo.ANTIALIAS_BEST)

        ctx.save()
        ctx.arc(cx, cy, r, 0.0, 2.0 * math.pi)
        ctx.clip()

        if self._pixbuf is not None:
            pw = float(self._pixbuf.get_width())
            ph = float(self._pixbuf.get_height())
            if pw > 0 and ph > 0:
                diameter = 2.0 * r
                scale = max(diameter / pw, diameter / ph)
                ctx.translate(cx - (pw * scale) / 2.0, cy - (ph * scale) / 2.0)
                ctx.scale(scale, scale)
                Gdk.cairo_set_source_pixbuf(ctx, self._pixbuf, 0.0, 0.0)
                ctx.get_source().set_filter(cairo.FILTER_BEST)
                ctx.paint()
        else:
            ctx.set_source_rgb(0.082, 0.161, 0.259)  # #152942
            ctx.paint()
            ctx.set_source_rgb(0.376, 0.647, 0.980)  # #60a5fa
            ctx.select_font_face('JetBrains Mono', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(r * 0.8)
            ext = ctx.text_extents(self._fallback_initials)
            ctx.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy - ext.height / 2.0 - ext.y_bearing)
            ctx.show_text(self._fallback_initials)

        ctx.restore()

        ctx.set_source_rgba(0.580, 0.639, 0.722, 0.35)
        ctx.set_line_width(1.2)
        ctx.arc(cx, cy, r, 0.0, 2.0 * math.pi)
        ctx.stroke()
        return False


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
        self.connect('draw', self._on_draw)
        self.connect('button-press-event', self._on_button_press)
        self.connect('motion-notify-event', self._on_motion)
        self.connect('button-release-event', self._on_button_release)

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
        self._opacity = max(MIN_IDLE_OVERLAY_OPACITY, min(MAX_IDLE_OVERLAY_OPACITY, float(opacity)))
        self._size_pct = max(MIN_IDLE_OVERLAY_SIZE_PCT, min(MAX_IDLE_OVERLAY_SIZE_PCT, int(size_pct)))
        if pos_x is not None:
            self._pos_x = max(0.0, min(1.0, float(pos_x)))
        if pos_y is not None:
            self._pos_y = max(0.0, min(1.0, float(pos_y)))
        self.queue_draw()

    def _box_metrics(self, w: float, h: float) -> Tuple[float, float, float, float, float]:
        pad = 6.0
        inner_w = max(8.0, w - 2.0 * pad)
        inner_h = max(8.0, h - 2.0 * pad)
        frac = self._size_pct / 100.0
        ow = inner_w if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT else max(10.0, inner_w * frac)
        oh = inner_h if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT else max(8.0, inner_h * frac)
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
