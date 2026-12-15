"""Compatibility facade re-exporting custom Cairo widgets from ui/widgets/."""

from xattendo_widget.ui.widgets import (
    CircularAvatar,
    CountedDaysBar,
    DayTimeline,
    GoalPlanProgressBar,
    HeaderIcon,
    HoverProgressBar,
    OverlaySizePreview,
    ProgressRing,
    _rounded_rect,
)

__all__ = [
    '_rounded_rect',
    'HeaderIcon',
    'ProgressRing',
    'DayTimeline',
    'HoverProgressBar',
    'GoalPlanProgressBar',
    'CountedDaysBar',
    'CircularAvatar',
    'OverlaySizePreview',
]
