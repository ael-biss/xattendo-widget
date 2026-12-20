"""Unit and GTK smoke tests for Dynamic Island animations, physics, and CSS."""

import os
import unittest

from xattendo_widget.ui.animations import (
    approach_exp,
    clamp01,
    ease_in_cubic,
    ease_in_out_cubic,
    ease_out_back,
    ease_out_cubic,
    ease_out_quint,
    lerp,
    lerp_rgb,
    spring_step,
)


class TestDynamicIslandAnimations(unittest.TestCase):
    def test_easing_curves_and_spring_convergence(self):
        self.assertEqual(clamp01(-0.5), 0.0)
        self.assertEqual(clamp01(1.5), 1.0)
        self.assertAlmostEqual(lerp(10.0, 20.0, 0.25), 12.5)
        self.assertEqual(lerp_rgb((0.0, 0.0, 0.0), (1.0, 0.5, 0.2), 0.5), (0.5, 0.25, 0.1))

        for fn in (ease_out_cubic, ease_in_cubic, ease_out_quint, ease_in_out_cubic):
            self.assertAlmostEqual(fn(0.0), 0.0, places=5)
            self.assertAlmostEqual(fn(1.0), 1.0, places=5)
            self.assertGreater(fn(0.5), 0.0)
            self.assertLess(fn(0.5), 1.0)

        # Dynamic Island ease_out_back overshoots slightly before settling at 1.0
        self.assertAlmostEqual(ease_out_back(0.0), 0.0, places=5)
        self.assertAlmostEqual(ease_out_back(1.0), 1.0, places=5)
        self.assertGreater(ease_out_back(0.65), 1.0)

        # Damped spring converges cleanly to target
        val, vel, settled = 0.0, 0.0, False
        for _ in range(180):
            val, vel, settled = spring_step(val, 1.0, vel, dt=1.0 / 60.0)
            if settled:
                break
        self.assertTrue(settled)
        self.assertAlmostEqual(val, 1.0, places=3)

        # Exponential smoothing approaches target monotonically
        cur = 0.0
        for _ in range(30):
            cur = approach_exp(cur, 1.0, 10.0, 1.0 / 60.0)
        self.assertGreater(cur, 0.98)
        self.assertLessEqual(cur, 1.0)

    def test_dynamic_island_css_parses_cleanly(self):
        if not os.environ.get("DISPLAY"):
            self.skipTest("No DISPLAY available")
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        from xattendo_widget.ui.styles import APP_CSS

        errors = []
        provider = Gtk.CssProvider()
        provider.connect(
            "parsing-error",
            lambda _p, sec, err: errors.append((sec.get_start_line(), err.message)),
        )
        provider.load_from_data(APP_CSS)
        self.assertEqual(errors, [], f"CSS parse errors: {errors}")
        self.assertIn(b".xattendo-pill.island-pulse", APP_CSS)
        self.assertIn(b".xattendo-pill.island-expanded", APP_CSS)

    def test_pill_and_popup_island_animators(self):
        if not os.environ.get("DISPLAY"):
            self.skipTest("No DISPLAY available")
        from run import AppController
        from xattendo_widget.ui.styles import install_css

        install_css()
        ctrl = AppController(simulate="active")
        try:
            pill = ctrl.pill
            self.assertIsNotNone(pill)

            # Live event pulse adds and clears Dynamic Island pulse CSS classes
            pill.island_animator.trigger_pulse("done", duration_ms=500)
            ctx = pill.pill.get_style_context()
            self.assertTrue(ctx.has_class("island-pulse"))
            self.assertTrue(ctx.has_class("island-pulse-green"))
            self.assertIsNotNone(pill.ring_widget._burst_start)
            pill.island_animator._end_pulse()
            self.assertFalse(ctx.has_class("island-pulse"))
            self.assertFalse(ctx.has_class("island-pulse-green"))

            # Sync state animates both ring and refresh icon
            pill.island_animator.set_syncing(True)
            self.assertTrue(pill.ring_widget._syncing)
            self.assertTrue(pill.popup_win.refresh_icon._spinning)
            pill.island_animator.set_syncing(False)
            self.assertFalse(pill.ring_widget._syncing)
            self.assertFalse(pill.popup_win.refresh_icon._spinning)

            # Opening popup marks pill as island-expanded; hiding clears it
            pill.popup_win.toggle_near(pill, pill.local_snapshot, pill.linked_state)
            self.assertTrue(pill.popup_win.get_visible())
            self.assertTrue(ctx.has_class("island-expanded"))
            self.assertEqual(pill.popup_win.animator._mode, "open")

            # Interactive toggle initiates smooth close retraction
            pill.popup_win.toggle_near(pill, pill.local_snapshot, pill.linked_state)
            self.assertTrue(pill.popup_win.animator.is_closing)
            self.assertFalse(ctx.has_class("island-expanded"))

            # Synchronous hide cancels closing animation cleanly
            pill.popup_win.hide()
            self.assertFalse(pill.popup_win.get_visible())
            self.assertFalse(pill.popup_win.animator.is_closing)
        finally:
            if ctrl.pill is not None:
                ctrl.pill.cleanup()
