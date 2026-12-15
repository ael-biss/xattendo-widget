"""CircularAvatar profile image widget."""

import math
import os
from typing import Optional

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk


class CircularAvatar(Gtk.DrawingArea):
    """Circular avatar widget with high-quality center-crop scaling and initials fallback."""

    def __init__(
        self, image_path: str, size: int = 40, fallback_initials: str = "AE"
    ) -> None:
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
        self.connect("draw", self._on_draw)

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
            ctx.select_font_face(
                "JetBrains Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD
            )
            ctx.set_font_size(r * 0.8)
            ext = ctx.text_extents(self._fallback_initials)
            ctx.move_to(
                cx - ext.width / 2.0 - ext.x_bearing,
                cy - ext.height / 2.0 - ext.y_bearing,
            )
            ctx.show_text(self._fallback_initials)

        ctx.restore()

        ctx.set_source_rgba(0.580, 0.639, 0.722, 0.35)
        ctx.set_line_width(1.2)
        ctx.arc(cx, cy, r, 0.0, 2.0 * math.pi)
        ctx.stroke()
        return False
