"""Color parsing and normalization helpers."""

import re
from typing import Tuple

from xattendo_widget.constants import DEFAULT_IDLE_OVERLAY_COLOR

_HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')


def normalize_hex_color(raw: object, default: str = DEFAULT_IDLE_OVERLAY_COLOR) -> str:
    """Validate #rrggbb hex color string and return lowercase normalized value."""
    if isinstance(raw, str):
        text = raw.strip()
        if _HEX_COLOR_RE.match(text):
            return text.lower()
    return default


def parse_hex_color(hex_color: str) -> Tuple[float, float, float]:
    """Convert a #rrggbb hex string into normalized (r, g, b) floats in [0.0, 1.0]."""
    clean = normalize_hex_color(hex_color, DEFAULT_IDLE_OVERLAY_COLOR)
    r = int(clean[1:3], 16) / 255.0
    g = int(clean[3:5], 16) / 255.0
    b = int(clean[5:7], 16) / 255.0
    return (r, g, b)
