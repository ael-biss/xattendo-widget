"""Unit tests for X11 top-bar bindings, idle monitor, overlay geometry, and sound service."""

import ctypes
import os
import tempfile
import unittest
from unittest.mock import patch

from xattendo_widget.core.calculator import campus_today
from xattendo_widget.models import UserConfig
from xattendo_widget.services.idle_monitor import IdleMonitor, XScreenSaverInfo
from xattendo_widget.services.sound_service import (
    SoundService,
    build_alert_wav_bytes,
    clamp_sound_volume,
)
from xattendo_widget.services.x11_topbar import (
    GENERIC_EVENT,
    XI_RAW_BUTTON_PRESS,
    XI_RAW_BUTTON_RELEASE,
    XI_RAW_KEY_PRESS,
    XI_RAW_KEY_RELEASE,
    XI_RAW_MOTION,
    XEvent,
    XGenericEventCookie,
    XIRawEvent,
    X11TopBarInputMonitor,
    set_xi_mask,
)


class TestIdleAndX11(unittest.TestCase):
    def test_x11_topbar_structs_and_masks(self):
        buf = (ctypes.c_ubyte * 4)()
        set_xi_mask(buf, XI_RAW_KEY_PRESS)
        set_xi_mask(buf, XI_RAW_KEY_RELEASE)
        set_xi_mask(buf, XI_RAW_BUTTON_PRESS)
        set_xi_mask(buf, XI_RAW_BUTTON_RELEASE)
        set_xi_mask(buf, XI_RAW_MOTION)
        self.assertTrue(buf[XI_RAW_KEY_PRESS >> 3] & (1 << (XI_RAW_KEY_PRESS & 7)))
        self.assertTrue(buf[XI_RAW_KEY_RELEASE >> 3] & (1 << (XI_RAW_KEY_RELEASE & 7)))
        self.assertTrue(
            buf[XI_RAW_BUTTON_PRESS >> 3] & (1 << (XI_RAW_BUTTON_PRESS & 7))
        )
        self.assertGreaterEqual(
            ctypes.sizeof(XEvent), 24 * ctypes.sizeof(ctypes.c_long)
        )
        self.assertGreater(ctypes.sizeof(XGenericEventCookie), 0)
        self.assertGreater(ctypes.sizeof(XIRawEvent), 0)

    def test_idle_monitor_and_keyboard_mouse_signals(self):
        self.assertGreater(ctypes.sizeof(XScreenSaverInfo), 0)

        monitor = IdleMonitor()
        # 1. Both libXss and record_activity present -> uses min(sys_idle, event_idle)
        with patch.object(
            monitor, "_query_xss_idle_seconds", return_value=300.0
        ), patch.object(monitor, "_query_mutter_idle_seconds", return_value=None):
            monitor.record_activity(mono_ts=100.0)
            self.assertAlmostEqual(
                monitor.get_idle_seconds(now_mono=110.0), 10.0, places=2
            )
            self.assertAlmostEqual(
                monitor.get_idle_seconds(now_mono=500.0), 300.0, places=2
            )

        # 2. Fallback to Mutter DBus when libXss is unavailable
        with patch.object(
            monitor, "_query_xss_idle_seconds", return_value=None
        ), patch.object(monitor, "_query_mutter_idle_seconds", return_value=275.0):
            monitor._last_activity_mono = None
            self.assertAlmostEqual(
                monitor.get_idle_seconds(now_mono=500.0), 275.0, places=2
            )

        # 3. X11TopBarInputMonitor fires on_activity on keyboard & mouse events without reading keycodes
        events = [
            (XI_RAW_KEY_PRESS, 0),
            (XI_RAW_KEY_RELEASE, 0),
            (XI_RAW_MOTION, 0),
            (XI_RAW_BUTTON_PRESS, 4),  # scroll wheel up
        ]
        activity_calls = []

        class _FakeLibX11:
            def __init__(self, ev_list):
                self._ev_list = list(ev_list)
                self._cur = None
                self.get_data_calls = 0

            def XPending(self, _dpy):
                return len(self._ev_list)

            def XNextEvent(self, _dpy, ev_ptr):
                evtype, detail = self._ev_list.pop(0)
                self._cur = (evtype, detail)
                ev = ctypes.cast(ev_ptr, ctypes.POINTER(XEvent)).contents
                ev.type = GENERIC_EVENT
                ev.xcookie.extension = 131
                ev.xcookie.evtype = evtype

            def XGetEventData(self, _dpy, cookie_ptr):
                self.get_data_calls += 1
                raw = XIRawEvent()
                raw.detail = self._cur[1]
                self._raw_ref = raw
                cookie = ctypes.cast(
                    cookie_ptr, ctypes.POINTER(XGenericEventCookie)
                ).contents
                cookie.data = ctypes.cast(ctypes.pointer(raw), ctypes.c_void_p).value
                return 1

            def XFreeEventData(self, _dpy, _cookie_ptr):
                return None

        for ev_item in events:
            fake_x11 = _FakeLibX11([ev_item])
            top_mon = X11TopBarInputMonitor(
                on_button_press=lambda *_a: None,
                on_button_release=lambda *_a: None,
                on_motion=lambda *_a: None,
                on_activity=lambda: activity_calls.append(ev_item[0]),
            )
            top_mon._dpy = 1
            top_mon._xi_opcode = 131
            top_mon._libx11 = fake_x11
            with patch.object(top_mon, "query_pointer", return_value=(10, 10, 0)):
                top_mon._on_x11_io(None, 0)
            if ev_item[0] in (XI_RAW_KEY_PRESS, XI_RAW_KEY_RELEASE):
                self.assertEqual(fake_x11.get_data_calls, 0)

        self.assertEqual(
            activity_calls,
            [XI_RAW_KEY_PRESS, XI_RAW_KEY_RELEASE, XI_RAW_MOTION, XI_RAW_BUTTON_PRESS],
        )

    def test_overlay_geometry_and_sound_service(self):
        try:
            from xattendo_widget.ui.idle_overlay import compute_overlay_geometry
            from xattendo_widget.ui.styles import APP_CSS
        except ImportError:
            self.skipTest("PyGObject (gi) not installed")

        # Palette check (Dynamic Island obsidian/emerald/amber/sky palette)
        css_text = APP_CSS.decode("utf-8")
        for hex_col in (
            "#30D158",
            "#FFD60A",
            "#38BDF8",
            "#F5F5F7",
            "#050507",
            "#111318",
        ):
            self.assertIn(hex_col, css_text)

        # Fullscreen (100%) ignores pos_x/pos_y
        self.assertEqual(
            compute_overlay_geometry(0, 0, 1920, 1080, 100, 0.0, 0.0),
            (0, 0, 1920, 1080),
        )
        # Partial centered (50%)
        self.assertEqual(
            compute_overlay_geometry(100, 50, 1920, 1080, 50, 0.5, 0.5),
            (580, 320, 960, 540),
        )
        # Partial top-left & bottom-right (50%)
        self.assertEqual(
            compute_overlay_geometry(100, 50, 1920, 1080, 50, 0.0, 0.0),
            (100, 50, 960, 540),
        )
        self.assertEqual(
            compute_overlay_geometry(100, 50, 1920, 1080, 50, 1.0, 1.0),
            (1060, 590, 960, 540),
        )
        # Clamped minimum (10%)
        self.assertEqual(
            compute_overlay_geometry(0, 0, 1920, 1080, 1), (864, 486, 192, 108)
        )

        # Sound service disabled by default & volume scaling across all presets
        self.assertEqual(clamp_sound_volume(150), 100)
        self.assertEqual(clamp_sound_volume(-5), 0)
        self.assertEqual(build_alert_wav_bytes(0), b"")
        for preset in ("soft_chime", "double_beep", "radar_ping", "warm_bell"):
            wav_bytes = build_alert_wav_bytes(70, kind=preset)
            self.assertTrue(
                wav_bytes.startswith(b"RIFF"), f"{preset} did not produce RIFF WAV"
            )
            self.assertGreater(len(wav_bytes), 1000)

        svc = SoundService()
        with patch(
            "xattendo_widget.services.sound_service.threading.Thread"
        ) as mock_thread:
            # Disabled by default -> never plays
            self.assertFalse(svc.play_alert(enabled=False, volume=80))
            mock_thread.assert_not_called()
            # Zero volume -> never plays
            self.assertFalse(svc.play_alert(enabled=True, volume=0))
            mock_thread.assert_not_called()
            # Enabled & positive volume -> starts async playback thread
            self.assertTrue(svc.play_alert(enabled=True, volume=60, kind="radar_ping"))
            mock_thread.assert_called_once()

        # Verify sound is pre-lock only (NOT triggered by goal notifications) and silenced on off days
        if os.environ.get("DISPLAY"):
            from run import AppController
            from xattendo_widget.models import DailyTargetProgress

            ctrl = AppController(simulate="active")
            try:
                pill = ctrl.pill
                pill.config_service.config.sound_enabled = True
                pill.config_service.config.sound_volume = 80
                with patch.object(pill.sound_service, "play_alert") as mock_play:
                    done_prog = DailyTargetProgress(
                        6.0, 2, 3 * 3600.0, 3 * 3600.0, 0.0, 1.0, True
                    )
                    pill._check_notifications(
                        done_prog, 3 * 3600.0, 30 * 3600.0, 30.0, "2026-11-25"
                    )
                    mock_play.assert_not_called()

                # Silence idle flash on off days
                pill.config_service.config.idle_flash_enabled = True
                pill.config_service.config.silence_idle_on_off_days = True
                pill.config_service.config.off_weekdays = [campus_today().weekday()]
                with patch.object(
                    pill.idle_coordinator, "effective_idle_seconds", return_value=999.0
                ):
                    self.assertFalse(pill._should_idle_flash(locked_now=False))
                    pill.config_service.config.silence_idle_on_off_days = False
                    self.assertTrue(pill._should_idle_flash(locked_now=False))

                # Switching Goals mode to Fixed enables manual daily mode
                pill.settings_win._draft_manual_enabled = False
                pill.settings_win._goal_mode_buttons["fixed"].clicked()
                self.assertTrue(pill.settings_win._draft_manual_enabled)

                # IdleFlashOverlay live allocation matches 100% and 50% of primary monitor
                from gi.repository import Gdk as _Gdk, Gtk as _Gtk

                disp = _Gdk.Display.get_default()
                mon = (
                    disp.get_primary_monitor() or disp.get_monitor(0) if disp else None
                )
                if mon is not None:
                    geo = mon.get_geometry()
                    pill.idle_overlay.preview(
                        "#ef4444", 0.25, duration_ms=400, size_pct=100
                    )
                    for _ in range(10):
                        while _Gtk.events_pending():
                            _Gtk.main_iteration_do(False)
                    self.assertEqual(pill.idle_overlay.get_allocated_width(), geo.width)
                    self.assertEqual(
                        pill.idle_overlay.get_allocated_height(), geo.height
                    )

                    pill.idle_overlay.preview(
                        "#ef4444",
                        0.25,
                        duration_ms=400,
                        size_pct=50,
                        pos_x=0.0,
                        pos_y=0.0,
                    )
                    for _ in range(10):
                        while _Gtk.events_pending():
                            _Gtk.main_iteration_do(False)
                    self.assertEqual(
                        pill.idle_overlay.get_allocated_width(),
                        int(round(geo.width * 0.5)),
                    )
                    self.assertEqual(
                        pill.idle_overlay.get_allocated_height(),
                        int(round(geo.height * 0.5)),
                    )
                    self.assertEqual(pill.idle_overlay.get_position(), (geo.x, geo.y))

                    pill.idle_overlay.preview(
                        "#ef4444",
                        0.25,
                        duration_ms=400,
                        size_pct=50,
                        pos_x=1.0,
                        pos_y=1.0,
                    )
                    for _ in range(10):
                        while _Gtk.events_pending():
                            _Gtk.main_iteration_do(False)
                    exp_w = int(round(geo.width * 0.5))
                    exp_h = int(round(geo.height * 0.5))
                    self.assertEqual(
                        pill.idle_overlay.get_position(),
                        (geo.x + geo.width - exp_w, geo.y + geo.height - exp_h),
                    )
                    pill.idle_overlay.hide_flash()

                # 5-minute cap on idle trigger spinbuttons
                pill.settings_win.idle_sec_spin.set_value(45)
                pill.settings_win.idle_min_spin.set_value(5)
                self.assertEqual(int(pill.settings_win.idle_sec_spin.get_value()), 0)
                self.assertEqual(
                    int(pill.settings_win.idle_sec_spin.get_adjustment().get_upper()), 0
                )
                pill.settings_win.idle_min_spin.set_value(4)
                self.assertEqual(
                    int(pill.settings_win.idle_sec_spin.get_adjustment().get_upper()),
                    59,
                )

                # Overlay position revealer hidden at 100%, revealed at 50%
                pill.settings_win.idle_overlay_size_scale.set_value(100)
                self.assertFalse(
                    pill.settings_win.overlay_position_revealer.get_reveal_child()
                )
                pill.settings_win.idle_overlay_size_scale.set_value(50)
                self.assertTrue(
                    pill.settings_win.overlay_position_revealer.get_reveal_child()
                )
                pill.settings_win._overlay_pos_buttons["top_left"].clicked()
                self.assertAlmostEqual(
                    pill.settings_win._draft_overlay_pos_x, 0.0, places=2
                )
                self.assertAlmostEqual(
                    pill.settings_win._draft_overlay_pos_y, 0.0, places=2
                )
                self.assertAlmostEqual(
                    pill.settings_win.overlay_size_preview._pos_x, 0.0, places=2
                )
                self.assertAlmostEqual(
                    pill.settings_win.overlay_size_preview._pos_y, 0.0, places=2
                )

                # Alerts master switches reveal/hide dependent cards & sub-controls while preserving settings
                pill.settings_win.idle_overlay_switch.set_active(True)
                pill.settings_win.sound_switch.set_active(True)
                self.assertTrue(
                    pill.settings_win.sound_controls_revealer.get_reveal_child()
                )
                self.assertFalse(pill.settings_win.sound_hint_lbl.get_visible())

                pill.settings_win.idle_flash_switch.set_active(True)
                self.assertTrue(
                    pill.settings_win.idle_flash_revealer.get_reveal_child()
                )
                self.assertTrue(
                    pill.settings_win.alerts_dependents_revealer.get_reveal_child()
                )
                self.assertFalse(
                    pill.settings_win.idle_flash_off_hint_lbl.get_visible()
                )

                pill.settings_win.idle_flash_switch.set_active(False)
                self.assertFalse(
                    pill.settings_win.idle_flash_revealer.get_reveal_child()
                )
                self.assertFalse(
                    pill.settings_win.alerts_dependents_revealer.get_reveal_child()
                )
                self.assertTrue(pill.settings_win.idle_flash_off_hint_lbl.get_visible())

                pill.settings_win.idle_flash_switch.set_active(True)
                self.assertTrue(
                    pill.settings_win.alerts_dependents_revealer.get_reveal_child()
                )
                self.assertTrue(pill.settings_win.idle_overlay_switch.get_active())
                self.assertTrue(pill.settings_win.sound_switch.get_active())

                pill.settings_win.sound_switch.set_active(False)
                self.assertFalse(
                    pill.settings_win.sound_controls_revealer.get_reveal_child()
                )
                self.assertTrue(pill.settings_win.sound_hint_lbl.get_visible())
            finally:
                if ctrl.pill is not None:
                    ctrl.pill.cleanup()
