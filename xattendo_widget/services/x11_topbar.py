"""X11 XInput2 raw pointer listener and fullscreen/lock detector for GNOME Top Bar Mode.

On GNOME Shell (X11/Mutter), an override-redirect (Gtk.WindowType.POPUP) window
renders visually on top of the GNOME top bar, but Mutter's Composite Overlay
Window claims X11 pointer input for the top panel strip (y < panel_height).
Listening to XInput2 raw events on the X11 root window receives clicks, drags,
and pointer motion reliably without GNOME extensions or extra packages.
"""

import ctypes
import ctypes.util
import os
import time
from typing import Callable, Optional, Tuple

from xattendo_widget.services.dev_logger import log_dev_event
from xattendo_widget.services.x11_bindings import (
    BUTTON1_MASK,
    BUTTON2_MASK,
    BUTTON3_MASK,
    GENERIC_EVENT,
    XA_ATOM,
    XA_WINDOW,
    XI_ALL_MASTER_DEVICES,
    XI_RAW_BUTTON_PRESS,
    XI_RAW_BUTTON_RELEASE,
    XI_RAW_KEY_PRESS,
    XI_RAW_KEY_RELEASE,
    XI_RAW_MOTION,
    X_SUCCESS,
    XErrorHandlerFunc,
    XEvent,
    XGenericEventCookie,
    XIEventMask,
    XIRawEvent,
    _IGNORE_ERROR_CB,
    _ignore_x11_error,
    _load_x11_libs,
    is_x11_session,
    query_fullscreen_active,
    set_xi_mask,
)

try:
    import gi

    gi.require_version("GLib", "2.0")
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
except (ImportError, ValueError):
    Gio = None
    GLib = None


MIN_MOTION_ACTIVITY_PX = 4
_SCREENSAVER_RECONCILE_INTERVAL_SEC = 5.0


class X11TopBarInputMonitor:
    """Watches global XInput2 pointer events and fullscreen/lock state on X11."""

    def __init__(
        self,
        on_button_press: Callable[[int, int, int], None],
        on_button_release: Callable[[int, int, int], None],
        on_motion: Callable[[int, int, int], None],
        on_screensaver_changed: Optional[Callable[[bool], None]] = None,
        on_activity: Optional[Callable[[], None]] = None,
        activity_only: bool = False,
        on_disconnected: Optional[Callable[[], None]] = None,
    ) -> None:
        self._on_button_press = on_button_press
        self._on_button_release = on_button_release
        self._on_motion = on_motion
        self._on_screensaver_changed = on_screensaver_changed
        self._on_activity = on_activity
        self._activity_only = bool(activity_only)
        self._on_disconnected = on_disconnected

        self._libx11: Optional[ctypes.CDLL] = None
        self._libxi: Optional[ctypes.CDLL] = None
        self._dpy: Optional[int] = None
        self._root: int = 0
        self._xi_opcode: int = 0
        self._io_watch_id: Optional[int] = None

        self._atom_active_win: int = 0
        self._atom_wm_state: int = 0
        self._atom_fullscreen: int = 0

        self._dbus: Optional[object] = None
        self._dbus_sub_id: Optional[int] = None
        self._screensaver_active: bool = False
        self._last_ss_reconcile_mono: float = 0.0
        self._last_activity_pointer: Optional[Tuple[int, int]] = None

    @property
    def active(self) -> bool:
        return self._dpy is not None and self._io_watch_id is not None

    @property
    def screensaver_active(self) -> bool:
        return self._screensaver_active

    def start(self) -> bool:
        if GLib is None or not is_x11_session():
            return False

        libx11, libxi = _load_x11_libs()
        if not libx11 or not libxi:
            return False

        dpy = libx11.XOpenDisplay(None)
        if not dpy:
            return False

        xi_opcode = ctypes.c_int(0)
        ev_base = ctypes.c_int(0)
        err_base = ctypes.c_int(0)
        if not libx11.XQueryExtension(
            dpy,
            b"XInputExtension",
            ctypes.byref(xi_opcode),
            ctypes.byref(ev_base),
            ctypes.byref(err_base),
        ):
            libx11.XCloseDisplay(dpy)
            return False

        major = ctypes.c_int(2)
        minor = ctypes.c_int(2)
        if (
            libxi.XIQueryVersion(dpy, ctypes.byref(major), ctypes.byref(minor))
            != X_SUCCESS
            or major.value < 2
        ):
            libx11.XCloseDisplay(dpy)
            return False

        root = libx11.XDefaultRootWindow(dpy)
        mask_buf = (ctypes.c_ubyte * 4)()
        set_xi_mask(mask_buf, XI_RAW_KEY_PRESS)
        set_xi_mask(mask_buf, XI_RAW_KEY_RELEASE)
        set_xi_mask(mask_buf, XI_RAW_BUTTON_PRESS)
        set_xi_mask(mask_buf, XI_RAW_BUTTON_RELEASE)
        set_xi_mask(mask_buf, XI_RAW_MOTION)

        evmask = XIEventMask()
        evmask.deviceid = XI_ALL_MASTER_DEVICES
        evmask.mask_len = 4
        evmask.mask = ctypes.cast(mask_buf, ctypes.POINTER(ctypes.c_ubyte))

        libxi.XISelectEvents(dpy, root, ctypes.byref(evmask), 1)
        libx11.XFlush(dpy)

        self._libx11 = libx11
        self._libxi = libxi
        self._dpy = dpy
        self._root = root
        self._xi_opcode = xi_opcode.value

        self._atom_active_win = libx11.XInternAtom(dpy, b"_NET_ACTIVE_WINDOW", 0)
        self._atom_wm_state = libx11.XInternAtom(dpy, b"_NET_WM_STATE", 0)
        self._atom_fullscreen = libx11.XInternAtom(dpy, b"_NET_WM_STATE_FULLSCREEN", 0)

        fd = libx11.XConnectionNumber(dpy)
        self._io_watch_id = GLib.io_add_watch(
            fd,
            GLib.PRIORITY_DEFAULT,
            GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR,
            self._on_x11_io,
        )

        self._setup_screensaver_watch()
        return True

    def _setup_screensaver_watch(self) -> None:
        if Gio is None:
            return
        try:
            self._dbus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._dbus_sub_id = self._dbus.signal_subscribe(
                "org.gnome.ScreenSaver",
                "org.gnome.ScreenSaver",
                "ActiveChanged",
                "/org/gnome/ScreenSaver",
                None,
                Gio.DBusSignalFlags.NONE,
                self._on_dbus_screensaver_signal,
            )
        except Exception:
            self._dbus = None
            self._dbus_sub_id = None

    def _on_dbus_screensaver_signal(
        self,
        _conn,
        _sender,
        _obj_path,
        _iface,
        _signal,
        params,
    ) -> None:
        try:
            is_active = bool(params.unpack()[0])
            self._screensaver_active = is_active
            log_dev_event("lock", "dbus_screensaver_changed", {"active": is_active})
            if self._on_screensaver_changed:
                self._on_screensaver_changed(is_active)
        except Exception:
            pass

    def reconcile_screensaver_active(
        self, force_clear_if_unlocked: bool = False
    ) -> bool:
        """Verify org.gnome.ScreenSaver GetActive when stuck True; returns current state."""
        if not self._screensaver_active:
            return False
        now_mono = time.monotonic()
        if (
            not force_clear_if_unlocked
            and (now_mono - self._last_ss_reconcile_mono)
            < _SCREENSAVER_RECONCILE_INTERVAL_SEC
        ):
            return self._screensaver_active
        self._last_ss_reconcile_mono = now_mono
        if self._dbus is not None and Gio is not None and GLib is not None:
            try:
                res = self._dbus.call_sync(
                    "org.gnome.ScreenSaver",
                    "/org/gnome/ScreenSaver",
                    "org.gnome.ScreenSaver",
                    "GetActive",
                    None,
                    GLib.VariantType("(b)"),
                    Gio.DBusCallFlags.NONE,
                    250,
                    None,
                )
                actual = bool(res.unpack()[0])
                if actual != self._screensaver_active:
                    self._screensaver_active = actual
                    log_dev_event(
                        "lock", "screensaver_reconciled", {"active": actual, "via": "dbus"}
                    )
                    if self._on_screensaver_changed:
                        self._on_screensaver_changed(actual)
                return self._screensaver_active
            except Exception:
                pass
        if force_clear_if_unlocked:
            self._screensaver_active = False
            log_dev_event(
                "lock", "screensaver_reconciled", {"active": False, "via": "user_activity"}
            )
            if self._on_screensaver_changed:
                self._on_screensaver_changed(False)
        return self._screensaver_active

    def query_pointer(self) -> Optional[Tuple[int, int, int]]:
        """Return current root-window pointer position and button/modifier mask (x_px, y_px, mask)."""
        if not self._dpy or not self._libx11:
            return None
        root_ret, child_ret = ctypes.c_ulong(0), ctypes.c_ulong(0)
        rx, ry, wx, wy = ctypes.c_int(0), ctypes.c_int(0), ctypes.c_int(0), ctypes.c_int(0)
        mask = ctypes.c_uint(0)
        ok = self._libx11.XQueryPointer(
            self._dpy, self._root, ctypes.byref(root_ret), ctypes.byref(child_ret),
            ctypes.byref(rx), ctypes.byref(ry), ctypes.byref(wx), ctypes.byref(wy),
            ctypes.byref(mask),
        )
        return (rx.value, ry.value, mask.value) if ok else None

    def is_fullscreen_active(self) -> bool:
        """Return True if the currently focused X11 window has _NET_WM_STATE_FULLSCREEN."""
        if not self._dpy or not self._libx11 or not self._atom_active_win:
            return False
        return query_fullscreen_active(
            self._libx11,
            self._dpy,
            self._root,
            self._atom_active_win,
            self._atom_wm_state,
            self._atom_fullscreen,
        )

    def _on_x11_io(self, _source, condition) -> bool:
        if not self._dpy or not self._libx11:
            return False
        if GLib is not None and (condition & (GLib.IO_HUP | GLib.IO_ERR)):
            log_dev_event("idle", "x11_io_disconnected", {"condition": int(condition)})
            self.stop()
            if self._on_disconnected is not None:
                self._on_disconnected()
            return False

        libx11 = self._libx11
        dpy = self._dpy
        event = XEvent()
        pending_motion = False
        had_activity = False

        while self._dpy is not None and libx11.XPending(dpy) > 0:
            libx11.XNextEvent(dpy, ctypes.byref(event))
            if event.type != GENERIC_EVENT:
                continue
            cookie = event.xcookie
            if cookie.extension != self._xi_opcode:
                continue

            evtype = cookie.evtype
            if evtype in (XI_RAW_KEY_PRESS, XI_RAW_KEY_RELEASE):
                had_activity = True
                continue

            if evtype == XI_RAW_MOTION:
                pending_motion = True
                continue

            if evtype not in (XI_RAW_BUTTON_PRESS, XI_RAW_BUTTON_RELEASE):
                continue

            had_activity = True
            if self._activity_only:
                continue

            if not libx11.XGetEventData(dpy, ctypes.byref(event.xcookie)):
                continue
            try:
                raw_ptr = ctypes.cast(event.xcookie.data, ctypes.POINTER(XIRawEvent))
                button = raw_ptr.contents.detail
            finally:
                libx11.XFreeEventData(dpy, ctypes.byref(event.xcookie))

            if button not in (1, 2, 3):
                continue

            pos = self.query_pointer()
            if pos is None:
                continue
            rx, ry, mask = pos
            self._last_activity_pointer = (rx, ry)
            if pending_motion:
                pending_motion = False
                self._on_motion(rx, ry, mask)
                if self._dpy is None:
                    return False

            if evtype == XI_RAW_BUTTON_PRESS:
                self._on_button_press(button, rx, ry)
            elif evtype == XI_RAW_BUTTON_RELEASE:
                self._on_button_release(button, rx, ry)
            if self._dpy is None:
                return False

        if pending_motion and self._dpy is not None:
            pos = self.query_pointer()
            if pos is not None:
                rx, ry, mask = pos
                if not self._activity_only:
                    self._on_motion(rx, ry, mask)
                if self._last_activity_pointer is None:
                    self._last_activity_pointer = (rx, ry)
                    had_activity = True
                else:
                    lx, ly = self._last_activity_pointer
                    if (abs(rx - lx) + abs(ry - ly)) >= MIN_MOTION_ACTIVITY_PX:
                        self._last_activity_pointer = (rx, ry)
                        had_activity = True

        if had_activity and self._on_activity is not None and self._dpy is not None:
            self._on_activity()

        return self._dpy is not None

    def stop(self) -> None:
        if self._io_watch_id is not None:
            GLib.source_remove(self._io_watch_id)
            self._io_watch_id = None
        if self._dbus is not None and self._dbus_sub_id is not None:
            try:
                self._dbus.signal_unsubscribe(self._dbus_sub_id)
            except Exception:
                pass
            self._dbus_sub_id = None
            self._dbus = None
        if self._dpy is not None and self._libx11 is not None:
            try:
                self._libx11.XCloseDisplay(self._dpy)
            except Exception:
                pass
            self._dpy = None
