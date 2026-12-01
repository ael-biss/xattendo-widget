"""Click-through fullscreen flash overlay window for pre-lock warnings during fullscreen video."""

import time
from typing import Optional, Tuple

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

from xattendo_widget.constants import (
    DEFAULT_IDLE_OVERLAY_COLOR,
    DEFAULT_IDLE_OVERLAY_OPACITY,
    IDLE_FLASH_INTERVAL_MS,
    MAX_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_OPACITY,
)
from xattendo_widget.models import normalize_hex_color, parse_hex_color
from xattendo_widget.services.x11_topbar import is_x11_session
from xattendo_widget.ui.styles import enable_rgba


class IdleFlashOverlay(Gtk.Window):
    """Non-interactive, click-through screen tint overlay for fullscreen video alerts."""

    def __init__(self) -> None:
        win_type = Gtk.WindowType.POPUP if is_x11_session() else Gtk.WindowType.TOPLEVEL
        super().__init__(type=win_type)
        self._color_hex: str = DEFAULT_IDLE_OVERLAY_COLOR
        self._rgb: Tuple[float, float, float] = parse_hex_color(self._color_hex)
        self._opacity: float = DEFAULT_IDLE_OVERLAY_OPACITY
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
        self.get_style_context().add_class('xattendo-transparent')

        self.connect('draw', self._on_draw)
        self.connect('realize', lambda *_: self._apply_click_through())
        self.connect('map', lambda *_: self._apply_click_through())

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
        self.resize(max(1, geo.width), max(1, geo.height))
        self.move(geo.x, geo.y)

    def _cancel_preview(self) -> None:
        if self._preview_timer_id is not None:
            GLib.source_remove(self._preview_timer_id)
            self._preview_timer_id = None
        self._preview_until = 0.0

    def _set_style(self, color_hex: str, opacity: float, phase_on: bool) -> None:
        self._color_hex = normalize_hex_color(color_hex, DEFAULT_IDLE_OVERLAY_COLOR)
        self._rgb = parse_hex_color(self._color_hex)
        self._opacity = max(MIN_IDLE_OVERLAY_OPACITY, min(MAX_IDLE_OVERLAY_OPACITY, float(opacity)))
        self._phase_on = bool(phase_on)

    def show_flash(self, color_hex: str, opacity: float, phase_on: bool) -> None:
        self._cancel_preview()
        self._set_style(color_hex, opacity, phase_on)
        if not self.get_visible():
            self._fit_to_monitor()
            self.show_all()
            gdk_win = self.get_window()
            if gdk_win is not None:
                try:
                    gdk_win.raise_()
                except Exception:
                    pass
            self._apply_click_through()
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
    ) -> None:
        self._cancel_preview()
        self._set_style(color_hex, opacity, True)
        self._preview_until = time.monotonic() + max(0.3, duration_ms / 1000.0)
        self._fit_to_monitor()
        self.show_all()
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
        ctx.set_source_rgba(r, g, b, fill_alpha)
        ctx.rectangle(0.0, 0.0, w, h)
        ctx.fill()

        border_alpha = min(0.95, self._opacity * 1.9) if self._phase_on else min(0.55, self._opacity * 0.75)
        ctx.set_source_rgba(r, g, b, border_alpha)
        ctx.set_line_width(10.0)
        ctx.rectangle(5.0, 5.0, max(1.0, w - 10.0), max(1.0, h - 10.0))
        ctx.stroke()
        ctx.restore()
        return False

    def cleanup(self) -> None:
        self.hide_flash()
        self.destroy()
