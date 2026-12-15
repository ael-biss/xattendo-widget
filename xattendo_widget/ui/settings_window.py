"""Compatibility facade re-exporting SettingsPanel and DurationStepper from ui/settings/."""

from xattendo_widget.ui.settings.controls import DurationStepper
from xattendo_widget.ui.settings.panel import SettingsPanel

__all__ = ['DurationStepper', 'SettingsPanel']
