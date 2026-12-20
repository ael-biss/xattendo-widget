"""Click-through configurable-size flash overlay window for pre-lock warnings."""

import math
import time
from typing import Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_COLOR,
    DEFAULT_IDLE_OVERLAY_OPACITY,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    IDLE_FLASH_INTERVAL_MS,
    MAX_IDLE_OVERLAY_OPACITY,
    MAX_IDLE_OVERLAY_SIZE_PCT,
    MIN_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_SIZE_PCT,
)
from xattendo_widget.models import normalize_hex_color, parse_hex_color
from xattendo_widget.services.x11_topbar import is_x11_session
from xattendo_widget.ui.styles import enable_rgba


def compute_overlay_geometry(
    mon_x: int,
    mon_y: int,
    mon_w: int,
    mon_h: int,
    size_pct: int,
    pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X,
    pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y,
) -> Tuple[int, int, int, int]:
    """Return positioned (x, y, width, height) for the given monitor rect, size %, and normalized pos."""
    pct = max(MIN_IDLE_OVERLAY_SIZE_PCT, min(MAX_IDLE_OVERLAY_SIZE_PCT, int(size_pct)))
    if pct >= MAX_IDLE_OVERLAY_SIZE_PCT:
        return (mon_x, mon_y, max(1, mon_w), max(1, mon_h))
    w = max(120, min(mon_w, int(round(mon_w * (pct / 100.0)))))
    h = max(80, min(mon_h, int(round(mon_h * (pct / 100.0)))))
    px = max(0.0, min(1.0, float(pos_x)))
    py = max(0.0, min(1.0, float(pos_y)))
    x = mon_x + int(round((mon_w - w) * px))
    y = mon_y + int(round((mon_h - h) * py))
    return (x, y, w, h)


def _rounded_rect(
    ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float
) -> None:
    r = min(r, w / 2.0, h / 2.0)
    if r <= 0 or w <= 0 or h <= 0:
        ctx.rectangle(x, y, w, h)
        return
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    ctx.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


class IdleFlashOverlay(Gtk.Window):
    """Non-interactive, click-through screen tint overlay (partial or full screen) for idle alerts."""

    def __init__(self) -> None:
        win_type = Gtk.WindowType.POPUP if is_x11_session() else Gtk.WindowType.TOPLEVEL
        super().__init__(type=win_type)
        self._color_hex: str = DEFAULT_IDLE_OVERLAY_COLOR
        self._rgb: Tuple[float, float, float] = parse_hex_color(self._color_hex)
        self._opacity: float = DEFAULT_IDLE_OVERLAY_OPACITY
        self._size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT
        self._pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X
        self._pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y
        self._phase_on: bool = False
        self._preview_timer_id: Optional[int] = None
        self._preview_until: float = 0.0

        self.set_decorated(False)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_resizable(False)
        if not is_x11_session():
            self.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        self.stick()
        enable_rgba(self)
        self.get_style_context().add_class("xattendo-transparent")

        self.connect("draw", self._on_draw)
        self.connect("realize", lambda *_: self._apply_click_through())
        self.connect("map", lambda *_: self._apply_click_through())

    def _apply_click_through(self) -> None:
        empty = cairo.Region()
        self.input_shape_combine_region(empty)
        gdk_win = self.get_window()
        if gdk_win is not None:
            gdk_win.input_shape_combine_region(empty, 0, 0)
            try:
                gdk_win.set_pass_through(True)
            except Exception:
                pass

    def _fit_to_monitor(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            return
        geo = monitor.get_geometry()
        x, y, w, h = compute_overlay_geometry(
            geo.x,
            geo.y,
            geo.width,
            geo.height,
            self._size_pct,
            pos_x=self._pos_x,
            pos_y=self._pos_y,
        )
        self.set_size_request(w, h)
        self.set_default_size(w, h)
        self.resize(w, h)
        self.move(x, y)
        gdk_win = self.get_window()
        if gdk_win is not None:
            gdk_win.move_resize(x, y, w, h)

    def _cancel_preview(self) -> None:
        if self._preview_timer_id is not None:
            GLib.source_remove(self._preview_timer_id)
            self._preview_timer_id = None
        self._preview_until = 0.0

    def _set_style(
        self,
        color_hex: str,
        opacity: float,
        phase_on: bool,
        size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT,
        pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X,
        pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y,
    ) -> None:
        self._color_hex = normalize_hex_color(color_hex, DEFAULT_IDLE_OVERLAY_COLOR)
        self._rgb = parse_hex_color(self._color_hex)
        self._opacity = max(
            MIN_IDLE_OVERLAY_OPACITY, min(MAX_IDLE_OVERLAY_OPACITY, float(opacity))
        )
        self._size_pct = max(
            MIN_IDLE_OVERLAY_SIZE_PCT, min(MAX_IDLE_OVERLAY_SIZE_PCT, int(size_pct))
        )
        self._pos_x = max(0.0, min(1.0, float(pos_x)))
        self._pos_y = max(0.0, min(1.0, float(pos_y)))
        self._phase_on = bool(phase_on)

    def show_flash(
        self,
        color_hex: str,
        opacity: float,
        phase_on: bool,
        size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT,
        pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X,
        pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y,
    ) -> None:
        self._cancel_preview()
        prev_geom = (self._size_pct, self._pos_x, self._pos_y)
        self._set_style(
            color_hex, opacity, phase_on, size_pct=size_pct, pos_x=pos_x, pos_y=pos_y
        )
        if (
            prev_geom != (self._size_pct, self._pos_x, self._pos_y)
            and self.get_visible()
        ):
            self.hide()
        if not self.get_visible():
            self._fit_to_monitor()
            self.show_all()
            self._fit_to_monitor()
            gdk_win = self.get_window()
            if gdk_win is not None:
                try:
                    gdk_win.raise_()
                except Exception:
                    pass
            self._apply_click_through()
        elif self._phase_on:
            gdk_win = self.get_window()
            if gdk_win is not None:
                try:
                    gdk_win.raise_()
                except Exception:
                    pass
        self.queue_draw()

    def hide_flash(self) -> None:
        self._cancel_preview()
        self._phase_on = False
        if self.get_visible():
            self.hide()

    def preview(
        self,
        color_hex: str,
        opacity: float,
        duration_ms: int = 1800,
        interval_ms: int = IDLE_FLASH_INTERVAL_MS,
        size_pct: int = DEFAULT_IDLE_OVERLAY_SIZE_PCT,
        pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X,
        pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y,
    ) -> None:
        self._cancel_preview()
        if self.get_visible():
            self.hide()
        self._set_style(
            color_hex, opacity, True, size_pct=size_pct, pos_x=pos_x, pos_y=pos_y
        )
        self._preview_until = time.monotonic() + max(0.3, duration_ms / 1000.0)
        self._fit_to_monitor()
        self.show_all()
        self._fit_to_monitor()
        gdk_win = self.get_window()
        if gdk_win is not None:
            try:
                gdk_win.raise_()
            except Exception:
                pass
        self._apply_click_through()
        self.queue_draw()
        self._preview_timer_id = GLib.timeout_add(interval_ms, self._on_preview_step)

    def _on_preview_step(self) -> bool:
        if time.monotonic() >= self._preview_until:
            self._preview_timer_id = None
            self.hide_flash()
            return False
        self._phase_on = not self._phase_on
        self.queue_draw()
        return True

    def _on_draw(self, _widget, ctx: cairo.Context) -> bool:
        w = float(self.get_allocated_width())
        h = float(self.get_allocated_height())
        if w <= 1 or h <= 1:
            return False

        ctx.save()
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(0.0, 0.0, 0.0, 0.0)
        ctx.paint()

        ctx.set_operator(cairo.OPERATOR_OVER)
        r, g, b = self._rgb
        fill_alpha = self._opacity if self._phase_on else self._opacity * 0.22
        radius = 0.0 if self._size_pct >= MAX_IDLE_OVERLAY_SIZE_PCT else 16.0

        ctx.set_source_rgba(r, g, b, fill_alpha)
        _rounded_rect(ctx, 0.0, 0.0, w, h, radius)
        ctx.fill()

        border_alpha = (
            min(0.95, self._opacity * 1.9)
            if self._phase_on
            else min(0.55, self._opacity * 0.75)
        )
        ctx.set_source_rgba(r, g, b, border_alpha)
        ctx.set_line_width(10.0)
        _rounded_rect(
            ctx,
            5.0,
            5.0,
            max(1.0, w - 10.0),
            max(1.0, h - 10.0),
            max(0.0, radius - 4.0),
        )
        ctx.stroke()
        ctx.restore()
        return False

    def cleanup(self) -> None:
        self.hide_flash()
        self.destroy()
