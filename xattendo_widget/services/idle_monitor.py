"""Global keyboard and mouse idle time monitor via X11 ScreenSaver (libXss) and Mutter DBus."""

import ctypes
import ctypes.util
import time
from typing import Optional, Tuple

from xattendo_widget.services.x11_topbar import is_x11_session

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
        self._libx11: Optional[ctypes.CDLL] = None
        self._libxss: Optional[ctypes.CDLL] = None
        self._dpy: Optional[int] = None
        self._root: int = 0
        self._xss_info = None
        self._xss_unavailable: bool = False
        self._dbus: Optional[object] = None
        self._mutter_unavailable: bool = False

    def record_activity(self, mono_ts: Optional[float] = None) -> None:
        """Record a user keyboard or mouse activity timestamp."""
        self._last_activity_mono = mono_ts if mono_ts is not None else time.monotonic()

    def _ensure_xss(self) -> bool:
        if self._dpy is not None and self._xss_info is not None:
            return True
        if self._xss_unavailable or not is_x11_session():
            return False

        libx11, libxss = _load_xss_libs()
        if not libx11 or not libxss:
            self._xss_unavailable = True
            return False

        dpy = libx11.XOpenDisplay(None)
        if not dpy:
            self._xss_unavailable = True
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
            self._xss_unavailable = True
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
                return None
            return max(0.0, float(self._xss_info.contents.idle) / 1000.0)
        except Exception:
            return None

    def _query_mutter_idle_seconds(self) -> Optional[float]:
        if self._mutter_unavailable or Gio is None or GLib is None:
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
                200,
                None,
            )
            idle_ms = res.unpack()[0]
            return max(0.0, float(idle_ms) / 1000.0)
        except Exception:
            self._mutter_unavailable = True
            return None

    def get_idle_seconds(self, now_mono: Optional[float] = None) -> Optional[float]:
        """Return seconds since last keyboard or mouse activity, or None if unavailable."""
        ts = now_mono if now_mono is not None else time.monotonic()
        sys_idle = self._query_xss_idle_seconds()
        if sys_idle is None:
            sys_idle = self._query_mutter_idle_seconds()

        event_idle = (
            max(0.0, ts - self._last_activity_mono)
            if self._last_activity_mono is not None
            else None
        )
        if sys_idle is not None and event_idle is not None:
            return min(sys_idle, event_idle)
        return sys_idle if sys_idle is not None else event_idle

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
