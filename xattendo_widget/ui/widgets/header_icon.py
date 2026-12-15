"""HeaderIcon Cairo/SVG drawing widget."""

import math
import os
from typing import Optional

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk

try:
    gi.require_version("Rsvg", "2.0")
    from gi.repository import Rsvg
except (ImportError, ValueError):
    Rsvg = None

from xattendo_widget.constants import PIN_ICON_PATH, RELOAD_ICON_PATH
from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect


class HeaderIcon(Gtk.DrawingArea):
    """Crisp SVG-backed (or Cairo-fallback) header icon ('pin', 'refresh', 'update', 'external_link')."""

    def __init__(self, icon_name: str, size: int = 15) -> None:
        super().__init__()
        self._icon_name = icon_name
        self._size = size
        self._active = False
        self._rsvg_handle = self._load_rsvg_handle(icon_name)
        self._svg_pixbuf: Optional[GdkPixbuf.Pixbuf] = self._load_svg_pixbuf(
            icon_name, size
        )
        self.set_size_request(size, size)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._on_draw)

    @staticmethod
    def _icon_svg_path(icon_name: str) -> Optional[str]:
        if icon_name == "pin":
            return PIN_ICON_PATH
        if icon_name == "refresh":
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
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    path, hi_size, hi_size, True
                )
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
        alpha = 1.0 if (self._icon_name != "pin" or self._active) else 0.62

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

        if self._icon_name == "pin":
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

        if self._icon_name == "update":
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

        if self._icon_name == "lock":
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

        if self._icon_name == "external_link":
            ctx.set_line_width(max(1.3, 1.5 * s))
            # Open square (bottom-left)
            ctx.move_to(cx + 1.0 * s, cy - 4.8 * s)
            ctx.line_to(cx - 3.8 * s, cy - 4.8 * s)
            ctx.arc_negative(
                cx - 3.8 * s, cy - 3.3 * s, 1.5 * s, -math.pi / 2.0, math.pi
            )
            ctx.line_to(cx - 5.3 * s, cy + 3.8 * s)
            ctx.arc_negative(
                cx - 3.8 * s, cy + 3.8 * s, 1.5 * s, math.pi, math.pi / 2.0
            )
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
