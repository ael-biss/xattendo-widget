"""X11 and XInput2 ctypes structures, constants, and shared-library loader."""

import ctypes
import ctypes.util
import os
from typing import Optional, Tuple


# X11 & XInput2 constants
GENERIC_EVENT = 35
XI_ALL_MASTER_DEVICES = 1
XI_RAW_KEY_PRESS = 13
XI_RAW_KEY_RELEASE = 14
XI_RAW_BUTTON_PRESS = 15
XI_RAW_BUTTON_RELEASE = 16
XI_RAW_MOTION = 17
XA_ATOM = 4
XA_WINDOW = 33
X_SUCCESS = 0
BUTTON1_MASK = 1 << 8
BUTTON2_MASK = 1 << 9
BUTTON3_MASK = 1 << 10


class XIEventMask(ctypes.Structure):
    _fields_ = [
        ("deviceid", ctypes.c_int),
        ("mask_len", ctypes.c_int),
        ("mask", ctypes.POINTER(ctypes.c_ubyte)),
    ]


class XGenericEventCookie(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("extension", ctypes.c_int),
        ("evtype", ctypes.c_int),
        ("cookie", ctypes.c_uint),
        ("data", ctypes.c_void_p),
    ]


class XEvent(ctypes.Union):
    _fields_ = [
        ("type", ctypes.c_int),
        ("xcookie", XGenericEventCookie),
        ("pad", ctypes.c_long * 24),
    ]


class XIRawEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("extension", ctypes.c_int),
        ("evtype", ctypes.c_int),
        ("time", ctypes.c_ulong),
        ("deviceid", ctypes.c_int),
        ("sourceid", ctypes.c_int),
        ("detail", ctypes.c_int),
        ("flags", ctypes.c_int),
    ]


XErrorHandlerFunc = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


def _ignore_x11_error(_dpy, _err) -> int:
    return 0


_IGNORE_ERROR_CB = XErrorHandlerFunc(_ignore_x11_error)


def is_x11_session() -> bool:
    """Return True if running under an X11 display session."""
    session = (os.environ.get("XDG_SESSION_TYPE") or "").lower()
    if session == "wayland":
        return False
    return bool(os.environ.get("DISPLAY"))


def set_xi_mask(mask_buf, event_id: int) -> None:
    """Set bit for an XInput2 event ID in a byte buffer (equivalent to XISetMask)."""
    mask_buf[event_id >> 3] |= 1 << (event_id & 7)


def _load_x11_libs() -> Tuple[Optional[ctypes.CDLL], Optional[ctypes.CDLL]]:
    x11_name = ctypes.util.find_library("X11") or "libX11.so.6"
    xi_name = ctypes.util.find_library("Xi") or "libXi.so.6"
    try:
        libx11 = ctypes.CDLL(x11_name)
        libxi = ctypes.CDLL(xi_name)
    except OSError:
        return (None, None)

    libx11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    libx11.XOpenDisplay.restype = ctypes.c_void_p

    libx11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    libx11.XCloseDisplay.restype = ctypes.c_int

    libx11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    libx11.XDefaultRootWindow.restype = ctypes.c_ulong

    libx11.XConnectionNumber.argtypes = [ctypes.c_void_p]
    libx11.XConnectionNumber.restype = ctypes.c_int

    libx11.XQueryExtension.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
    ]
    libx11.XQueryExtension.restype = ctypes.c_int

    libx11.XFlush.argtypes = [ctypes.c_void_p]
    libx11.XFlush.restype = ctypes.c_int

    libx11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
    libx11.XSync.restype = ctypes.c_int

    libx11.XPending.argtypes = [ctypes.c_void_p]
    libx11.XPending.restype = ctypes.c_int

    libx11.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.POINTER(XEvent)]
    libx11.XNextEvent.restype = ctypes.c_int

    libx11.XGetEventData.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(XGenericEventCookie),
    ]
    libx11.XGetEventData.restype = ctypes.c_int

    libx11.XFreeEventData.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(XGenericEventCookie),
    ]
    libx11.XFreeEventData.restype = None

    libx11.XQueryPointer.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_uint),
    ]
    libx11.XQueryPointer.restype = ctypes.c_int

    libx11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    libx11.XInternAtom.restype = ctypes.c_ulong

    libx11.XGetWindowProperty.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_long,
        ctypes.c_long,
        ctypes.c_int,
        ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    libx11.XGetWindowProperty.restype = ctypes.c_int

    libx11.XFree.argtypes = [ctypes.c_void_p]
    libx11.XFree.restype = ctypes.c_int

    libx11.XSetErrorHandler.argtypes = [ctypes.c_void_p]
    libx11.XSetErrorHandler.restype = ctypes.c_void_p

    libxi.XIQueryVersion.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
    ]
    libxi.XIQueryVersion.restype = ctypes.c_int

    libxi.XISelectEvents.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.POINTER(XIEventMask),
        ctypes.c_int,
    ]
    libxi.XISelectEvents.restype = ctypes.c_int

    return (libx11, libxi)


def query_fullscreen_active(
    libx11: ctypes.CDLL,
    dpy: int,
    root: int,
    atom_active_win: int,
    atom_wm_state: int,
    atom_fullscreen: int,
) -> bool:
    """Return True if the focused X11 window currently has _NET_WM_STATE_FULLSCREEN."""
    if not dpy or not libx11 or not atom_active_win:
        return False

    actual_type = ctypes.c_ulong(0)
    actual_format = ctypes.c_int(0)
    nitems = ctypes.c_ulong(0)
    bytes_after = ctypes.c_ulong(0)
    prop = ctypes.c_void_p(0)

    prev_handler = libx11.XSetErrorHandler(
        ctypes.cast(_IGNORE_ERROR_CB, ctypes.c_void_p)
    )
    try:
        status = libx11.XGetWindowProperty(
            dpy,
            root,
            atom_active_win,
            0,
            1,
            0,
            XA_WINDOW,
            ctypes.byref(actual_type),
            ctypes.byref(actual_format),
            ctypes.byref(nitems),
            ctypes.byref(bytes_after),
            ctypes.byref(prop),
        )
        if status != X_SUCCESS or not prop.value or nitems.value < 1:
            if prop.value:
                libx11.XFree(prop)
            return False

        active_win = ctypes.cast(prop, ctypes.POINTER(ctypes.c_ulong))[0]
        libx11.XFree(prop)
        prop = ctypes.c_void_p(0)
        if not active_win:
            return False

        status = libx11.XGetWindowProperty(
            dpy,
            active_win,
            atom_wm_state,
            0,
            64,
            0,
            XA_ATOM,
            ctypes.byref(actual_type),
            ctypes.byref(actual_format),
            ctypes.byref(nitems),
            ctypes.byref(bytes_after),
            ctypes.byref(prop),
        )
        libx11.XSync(dpy, 0)
        if status != X_SUCCESS or not prop.value or actual_format.value != 32:
            if prop.value:
                libx11.XFree(prop)
            return False

        atoms = ctypes.cast(prop, ctypes.POINTER(ctypes.c_ulong))
        is_fs = any(atoms[i] == atom_fullscreen for i in range(nitems.value))
        libx11.XFree(prop)
        return is_fs
    except Exception:
        if prop.value:
            libx11.XFree(prop)
        return False
    finally:
        libx11.XSetErrorHandler(prev_handler)
