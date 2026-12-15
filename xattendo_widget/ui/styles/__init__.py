"""Centralized deep-navy & sky-blue/mint/gold GTK3 stylesheet and icon helpers."""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

from xattendo_widget.ui.styles.controls import CONTROLS_CSS
from xattendo_widget.ui.styles.dialogs import DIALOGS_CSS
from xattendo_widget.ui.styles.goals import GOALS_CSS
from xattendo_widget.ui.styles.helpers import (
    apply_rtl_layout,
    enable_rgba,
    load_state_icon,
)
from xattendo_widget.ui.styles.hover_and_disclosure import HOVER_AND_DISCLOSURE_CSS
from xattendo_widget.ui.styles.pill import PILL_CSS
from xattendo_widget.ui.styles.popup import POPUP_CSS
from xattendo_widget.ui.styles.settings import SETTINGS_CSS
from xattendo_widget.ui.styles.tables_and_sliders import TABLES_AND_SLIDERS_CSS

APP_CSS = (
    PILL_CSS
    + POPUP_CSS
    + DIALOGS_CSS
    + CONTROLS_CSS
    + TABLES_AND_SLIDERS_CSS
    + SETTINGS_CSS
    + GOALS_CSS
    + HOVER_AND_DISCLOSURE_CSS
)


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(APP_CSS)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


__all__ = [
    "APP_CSS",
    "install_css",
    "enable_rgba",
    "load_state_icon",
    "apply_rtl_layout",
]
