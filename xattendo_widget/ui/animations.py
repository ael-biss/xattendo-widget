"""Spring physics, easing curves, and lightweight GLib frame ticker for Dynamic Island animations."""

import math
import time
from typing import Callable, Optional, Tuple

try:
    import gi

    gi.require_version("GLib", "2.0")
    from gi.repository import GLib
except Exception:  # pragma: no cover - headless fallback
    GLib = None


def clamp01(t: float) -> float:
    """Clamp a normalized progress value to [0.0, 1.0]."""
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return float(t)


def lerp(a: float, b: float, t: float) -> float:
    """Linearly interpolate between a and b."""
    return a + (b - a) * t


def lerp_rgb(
    c1: Tuple[float, float, float],
    c2: Tuple[float, float, float],
    t: float,
) -> Tuple[float, float, float]:
    """Linearly interpolate between two normalized RGB tuples."""
    ct = clamp01(t)
    return (
        lerp(c1[0], c2[0], ct),
        lerp(c1[1], c2[1], ct),
        lerp(c1[2], c2[2], ct),
    )


def ease_out_cubic(t: float) -> float:
    """Decelerating cubic curve for snappy Dynamic Island settles."""
    u = 1.0 - clamp01(t)
    return 1.0 - u * u * u


def ease_in_cubic(t: float) -> float:
    """Accelerating cubic curve for crisp collapse/dismiss motions."""
    u = clamp01(t)
    return u * u * u


def ease_out_quint(t: float) -> float:
    """Ultra-smooth Apple-style quintic deceleration curve."""
    u = 1.0 - clamp01(t)
    return 1.0 - (u * u * u * u * u)


def ease_in_out_cubic(t: float) -> float:
    """Symmetric S-curve for morphing transitions."""
    u = clamp01(t)
    if u < 0.5:
        return 4.0 * u * u * u
    v = -2.0 * u + 2.0
    return 1.0 - (v * v * v) / 2.0


def ease_out_back(t: float, overshoot: float = 1.35) -> float:
    """Spring-like ease-out with subtle Dynamic Island overshoot and settle."""
    u = clamp01(t)
    c3 = overshoot + 1.0
    v = u - 1.0
    return 1.0 + c3 * (v * v * v) + overshoot * (v * v)


def spring_step(
    value: float,
    target: float,
    velocity: float,
    *,
    stiffness: float = 280.0,
    damping: float = 24.0,
    dt: float = 1.0 / 60.0,
    epsilon: float = 0.001,
) -> Tuple[float, float, bool]:
    """Advance a 1D critically/under-damped spring by dt seconds.

    Returns (new_value, new_velocity, settled).
    """
    step_dt = max(0.001, min(0.05, float(dt)))
    force = -stiffness * (value - target)
    damp = -damping * velocity
    accel = force + damp
    new_vel = velocity + accel * step_dt
    new_val = value + new_vel * step_dt
    if abs(target - new_val) <= epsilon and abs(new_vel) <= epsilon * 10.0:
        return (target, 0.0, True)
    return (new_val, new_vel, False)


def approach_exp(current: float, target: float, speed: float, dt: float) -> float:
    """Frame-rate independent exponential smoothing toward target."""
    factor = 1.0 - math.exp(-max(0.1, speed) * max(0.0, min(0.1, dt)))
    return current + (target - current) * factor


class FrameTicker:
    """Lightweight GLib frame-loop driver that runs only while active."""

    def __init__(
        self,
        callback: Callable[[float], bool],
        interval_ms: int = 16,
    ) -> None:
        self._callback = callback
        self._interval_ms = max(10, int(interval_ms))
        self._source_id: Optional[int] = None
        self._last_mono: float = 0.0

    @property
    def running(self) -> bool:
        return self._source_id is not None

    def start(self) -> None:
        if self._source_id is not None or GLib is None:
            return
        self._last_mono = time.monotonic()
        self._source_id = GLib.timeout_add(self._interval_ms, self._on_frame)

    def stop(self) -> None:
        if self._source_id is not None and GLib is not None:
            try:
                GLib.source_remove(self._source_id)
            except Exception:
                pass
        self._source_id = None

    def _on_frame(self) -> bool:
        now = time.monotonic()
        dt = max(0.004, min(0.06, now - self._last_mono))
        self._last_mono = now
        keep_running = False
        try:
            keep_running = bool(self._callback(dt))
        except Exception:
            keep_running = False
        if not keep_running:
            self._source_id = None
            return False
        return True
