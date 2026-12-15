"""Centralized deep-navy & sky-blue/mint/gold GTK3 stylesheet and icon helpers."""

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gtk

from xattendo_widget.ui.styles._legacy_css import APP_CSS
from xattendo_widget.ui.styles.helpers import apply_rtl_layout, enable_rgba, load_state_icon


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(APP_CSS)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


__all__ = [
    'APP_CSS',
    'install_css',
    'enable_rgba',
    'load_state_icon',
    'apply_rtl_layout',
]
