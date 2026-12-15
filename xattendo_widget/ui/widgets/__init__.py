"""Custom Cairo-rendered widgets."""

from xattendo_widget.ui.widgets.avatar import CircularAvatar
from xattendo_widget.ui.widgets.cairo_utils import _rounded_rect
from xattendo_widget.ui.widgets.counted_days_bar import CountedDaysBar
from xattendo_widget.ui.widgets.day_timeline import DayTimeline
from xattendo_widget.ui.widgets.header_icon import HeaderIcon
from xattendo_widget.ui.widgets.overlay_preview import OverlaySizePreview
from xattendo_widget.ui.widgets.progress_bars import (
    GoalPlanProgressBar,
    HoverProgressBar,
)
from xattendo_widget.ui.widgets.progress_ring import ProgressRing

__all__ = [
    "_rounded_rect",
    "HeaderIcon",
    "ProgressRing",
    "DayTimeline",
    "HoverProgressBar",
    "GoalPlanProgressBar",
    "CountedDaysBar",
    "CircularAvatar",
    "OverlaySizePreview",
]
