"""GTK3 RGBA, state icon loading, and RTL layout helpers."""

import os
from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk

from xattendo_widget.constants import ALERT_ICON_PATH, DEFAULT_ICON_PATH, DONE_ICON_PATH


def enable_rgba(window: Gtk.Window) -> None:
    window.set_app_paintable(True)
    screen = window.get_screen()
    visual = screen.get_rgba_visual()
    if visual is not None and screen.is_composited():
        window.set_visual(visual)


def load_state_icon(size: int, state: str = "normal") -> Optional[GdkPixbuf.Pixbuf]:
    if state == "done":
        path = DONE_ICON_PATH
    elif state == "alert":
        path = ALERT_ICON_PATH
    else:
        path = DEFAULT_ICON_PATH
    if os.path.exists(path):
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
        except Exception:
            pass
    return None


def apply_rtl_layout(root: Gtk.Widget, rtl: bool, ltr_widgets=()) -> None:
    """Recursively apply RTL or LTR direction across a GTK3 widget tree."""
    direction = Gtk.TextDirection.RTL if rtl else Gtk.TextDirection.LTR
    Gtk.Widget.set_default_direction(direction)
    ltr_set = set(ltr_widgets)

    def _walk(widget: Gtk.Widget) -> None:
        if widget in ltr_set:
            widget.set_direction(Gtk.TextDirection.LTR)
            return
        widget.set_direction(direction)
        if isinstance(widget, Gtk.Label) and widget.get_line_wrap():
            widget.set_justify(
                Gtk.Justification.RIGHT if rtl else Gtk.Justification.LEFT
            )
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                _walk(child)

    _walk(root)
    root.queue_resize()
