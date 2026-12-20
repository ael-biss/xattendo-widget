"""Global keyboard and mouse idle time monitor via X11 ScreenSaver (libXss) and Mutter DBus."""

import ctypes
import ctypes.util
import time
from typing import Any, Dict, Optional, Tuple

from xattendo_widget.services.dev_logger import log_dev_event
from xattendo_widget.services.x11_topbar import is_x11_session

_BACKEND_RETRY_BACKOFF_SEC = 30.0

try:
    import gi

    gi.require_version("Gio", "2.0")
    gi.require_version("GLib", "2.0")
    from gi.repository import Gio, GLib
except (ImportError, ValueError):
    Gio = None
    GLib = None


class XScreenSaverInfo(ctypes.Structure):
    """Matches XScreenSaverInfo in <X11/extensions/scrnsaver.h>."""

    _fields_ = [
        ("window", ctypes.c_ulong),
        ("state", ctypes.c_int),
        ("kind", ctypes.c_int),
        ("til_or_since", ctypes.c_ulong),
        ("idle", ctypes.c_ulong),
        ("event_mask", ctypes.c_ulong),
    ]


def _load_xss_libs() -> Tuple[Optional[ctypes.CDLL], Optional[ctypes.CDLL]]:
    """Load libX11 and libXss with ctypes signatures for idle querying."""
    x11_name = ctypes.util.find_library("X11") or "libX11.so.6"
    xss_name = ctypes.util.find_library("Xss") or "libXss.so.1"
    try:
        libx11 = ctypes.CDLL(x11_name)
        libxss = ctypes.CDLL(xss_name)
    except OSError:
        return (None, None)

    libx11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    libx11.XOpenDisplay.restype = ctypes.c_void_p

    libx11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    libx11.XCloseDisplay.restype = ctypes.c_int

    libx11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    libx11.XDefaultRootWindow.restype = ctypes.c_ulong

    libx11.XFree.argtypes = [ctypes.c_void_p]
    libx11.XFree.restype = ctypes.c_int

    libxss.XScreenSaverQueryExtension.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
    ]
    libxss.XScreenSaverQueryExtension.restype = ctypes.c_int

    libxss.XScreenSaverAllocInfo.argtypes = []
    libxss.XScreenSaverAllocInfo.restype = ctypes.POINTER(XScreenSaverInfo)

    libxss.XScreenSaverQueryInfo.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.POINTER(XScreenSaverInfo),
    ]
    libxss.XScreenSaverQueryInfo.restype = ctypes.c_int

    return (libx11, libxss)


class IdleMonitor:
    """Tracks time since last global keyboard or mouse activity."""

    def __init__(self) -> None:
        self._last_activity_mono: Optional[float] = None
        self._raw_input_active: bool = False
        self._libx11: Optional[ctypes.CDLL] = None
        self._libxss: Optional[ctypes.CDLL] = None
        self._dpy: Optional[int] = None
        self._root: int = 0
        self._xss_info = None
        self._xss_unavailable: bool = False
        self._xss_retry_after_mono: float = 0.0
        self._dbus: Optional[object] = None
        self._mutter_retry_after_mono: float = 0.0

    def set_raw_input_active(
        self, active: bool, mono_ts: Optional[float] = None
    ) -> None:
        """Inform IdleMonitor whether continuous XInput2 raw activity monitoring is live."""
        self._raw_input_active = bool(active)
        if self._raw_input_active and self._last_activity_mono is None:
            ts = mono_ts if mono_ts is not None else time.monotonic()
            seed_idle = self._query_xss_idle_seconds()
            if seed_idle is None:
                seed_idle = self._query_mutter_idle_seconds()
            self._last_activity_mono = max(0.0, ts - (seed_idle or 0.0))
        log_dev_event(
            "idle",
            "raw_input_monitor_state",
            {
                "active": self._raw_input_active,
                "seeded_last_activity": self._last_activity_mono is not None,
            },
        )

    def record_activity(self, mono_ts: Optional[float] = None) -> None:
        """Record a user keyboard or mouse activity timestamp."""
        self._last_activity_mono = mono_ts if mono_ts is not None else time.monotonic()

    def _ensure_xss(self) -> bool:
        if self._dpy is not None and self._xss_info is not None:
            return True
        if self._xss_unavailable or not is_x11_session():
            return False
        if time.monotonic() < self._xss_retry_after_mono:
            return False

        libx11, libxss = _load_xss_libs()
        if not libx11 or not libxss:
            self._xss_unavailable = True
            return False

        dpy = libx11.XOpenDisplay(None)
        if not dpy:
            self._xss_retry_after_mono = time.monotonic() + _BACKEND_RETRY_BACKOFF_SEC
            log_dev_event("idle", "xss_open_display_failed", {})
            return False

        ev_base = ctypes.c_int(0)
        err_base = ctypes.c_int(0)
        if not libxss.XScreenSaverQueryExtension(
            dpy, ctypes.byref(ev_base), ctypes.byref(err_base)
        ):
            libx11.XCloseDisplay(dpy)
            self._xss_unavailable = True
            return False

        info = libxss.XScreenSaverAllocInfo()
        if not info:
            libx11.XCloseDisplay(dpy)
            self._xss_retry_after_mono = time.monotonic() + _BACKEND_RETRY_BACKOFF_SEC
            return False

        self._libx11 = libx11
        self._libxss = libxss
        self._dpy = dpy
        self._root = libx11.XDefaultRootWindow(dpy)
        self._xss_info = info
        return True

    def _query_xss_idle_seconds(self) -> Optional[float]:
        if not self._ensure_xss():
            return None
        try:
            ok = self._libxss.XScreenSaverQueryInfo(
                self._dpy, self._root, self._xss_info
            )
            if not ok:
                log_dev_event(
                    "idle",
                    "xss_query_failed",
                    {},
                    throttle_key="xss_query_failed",
                    min_interval_sec=30.0,
                )
                return None
            return max(0.0, float(self._xss_info.contents.idle) / 1000.0)
        except Exception as exc:
            log_dev_event(
                "idle",
                "xss_query_exception",
                {"error": str(exc)},
                throttle_key="xss_query_exc",
                min_interval_sec=30.0,
            )
            return None

    def _query_mutter_idle_seconds(self) -> Optional[float]:
        if Gio is None or GLib is None:
            return None
        now_mono = time.monotonic()
        if now_mono < self._mutter_retry_after_mono:
            return None
        try:
            if self._dbus is None:
                self._dbus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            res = self._dbus.call_sync(
                "org.gnome.Mutter.IdleMonitor",
                "/org/gnome/Mutter/IdleMonitor/Core",
                "org.gnome.Mutter.IdleMonitor",
                "GetIdletime",
                None,
                GLib.VariantType("(t)"),
                Gio.DBusCallFlags.NONE,
                350,
                None,
            )
            idle_ms = res.unpack()[0]
            return max(0.0, float(idle_ms) / 1000.0)
        except Exception as exc:
            self._mutter_retry_after_mono = now_mono + _BACKEND_RETRY_BACKOFF_SEC
            self._dbus = None
            log_dev_event(
                "idle",
                "mutter_query_backoff",
                {"error": str(exc), "retry_in_sec": _BACKEND_RETRY_BACKOFF_SEC},
                throttle_key="mutter_backoff",
                min_interval_sec=30.0,
            )
            return None

    def get_idle_diagnostics(
        self, now_mono: Optional[float] = None
    ) -> Dict[str, Any]:
        """Return effective idle seconds plus raw readings from each idle backend."""
        ts = now_mono if now_mono is not None else time.monotonic()
        xss_idle = self._query_xss_idle_seconds()
        mutter_idle = (
            self._query_mutter_idle_seconds()
            if (xss_idle is None or __debug__)
            else None
        )
        event_idle = (
            max(0.0, ts - self._last_activity_mono)
            if self._last_activity_mono is not None
            else None
        )

        # When continuous XInput2 raw hardware monitoring is active, trust event_idle
        # so XResetScreenSaver calls from browsers/video/Electron cannot mask real
        # keyboard/mouse inactivity and let the workstation auto-lock.
        if self._raw_input_active and event_idle is not None:
            effective: Optional[float] = event_idle
            source = "xinput2_raw"
        else:
            sys_idle = xss_idle if xss_idle is not None else mutter_idle
            if sys_idle is not None and event_idle is not None:
                effective = min(sys_idle, event_idle)
                source = "min_sys_event"
            elif sys_idle is not None:
                effective = sys_idle
                source = "xss" if xss_idle is not None else "mutter"
            else:
                effective = event_idle
                source = "event_only" if event_idle is not None else "none"

        return {
            "effective": effective,
            "source": source,
            "event_idle": event_idle,
            "xss_idle": xss_idle,
            "mutter_idle": mutter_idle,
            "raw_input_active": self._raw_input_active,
        }

    def get_idle_seconds(self, now_mono: Optional[float] = None) -> Optional[float]:
        """Return seconds since last keyboard or mouse activity, or None if unavailable."""
        return self.get_idle_diagnostics(now_mono=now_mono)["effective"]

    def stop(self) -> None:
        """Release X11 display and XScreenSaverInfo resources."""
        if self._xss_info is not None and self._libx11 is not None:
            try:
                self._libx11.XFree(self._xss_info)
            except Exception:
                pass
            self._xss_info = None
        if self._dpy is not None and self._libx11 is not None:
            try:
                self._libx11.XCloseDisplay(self._dpy)
            except Exception:
                pass
            self._dpy = None
        self._dbus = None
