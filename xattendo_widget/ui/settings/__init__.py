"""4-tab Settings panel subpackage."""

__all__ = ["DurationStepper", "SettingsPanel"]


def __getattr__(name: str):
    if name == "DurationStepper":
        from xattendo_widget.ui.settings.controls import DurationStepper

        return DurationStepper
    if name == "SettingsPanel":
        from xattendo_widget.ui.settings.panel import SettingsPanel

        return SettingsPanel
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
