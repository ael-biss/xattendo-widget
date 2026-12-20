"""Floating & GNOME Top-Bar Pill subpackage."""

__all__ = ["PillWindow"]


def __getattr__(name: str):
    if name == "PillWindow":
        from xattendo_widget.ui.pill.window import PillWindow

        return PillWindow
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
