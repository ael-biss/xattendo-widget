"""Positioning, monitor geometry, and raw X11 / GTK drag handling for PillWindow."""

import time
from typing import Tuple

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from xattendo_widget.services.x11_topbar import BUTTON1_MASK, BUTTON2_MASK


class PillPositionController:
    def __init__(self, pill) -> None:
        self.pill = pill

    def get_monitor_metrics(self) -> Tuple[Gdk.Rectangle, int]:
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geo = monitor.get_geometry()
        wa = monitor.get_workarea()
        raw_panel_h = wa.y - geo.y
        panel_h = raw_panel_h if 16 <= raw_panel_h <= 64 else 28
        return (geo, panel_h)

    def top_bar_y(self) -> int:
        geo, panel_h = self.get_monitor_metrics()
        _, height = self.pill.get_size()
        return geo.y + max(0, (panel_h - height) // 2)

    def move_to(self, x: int, y: int) -> None:
        self.pill._pos_x = x
        self.pill._pos_y = y
        self.pill.move(x, y)

    def get_screen_rect(self) -> Tuple[int, int, int, int]:
        width, height = self.pill.get_size()
        if self.pill._top_bar_mode:
            return (self.pill._pos_x, self.pill._pos_y, width, height)
        px, py = self.pill.get_position()
        return (px, py, width, height)

    def clamp_position(self, x: int, y: int) -> Tuple[int, int]:
        geo, panel_h = self.get_monitor_metrics()
        width, height = self.pill.get_size()
        min_x = geo.x + 4
        max_x = geo.x + geo.width - max(width, 120) - 4
        if self.pill._top_bar_mode:
            return (max(min_x, min(x, max_x)), self.top_bar_y())
        min_y = geo.y + panel_h
        max_y = geo.y + geo.height - max(height, 30) - 4
        return (max(min_x, min(x, max_x)), max(min_y, min(y, max_y)))

    def on_size_allocate(self, _widget, _allocation) -> None:
        if not self.pill._top_bar_mode or self.pill._hidden_by_env:
            return
        nx, ny = self.clamp_position(self.pill._pos_x, self.top_bar_y())
        if nx != self.pill._pos_x or ny != self.pill._pos_y:
            self.move_to(nx, ny)

    def apply_initial_position(self) -> bool:
        cfg = self.pill.config_service.config
        if self.pill._top_bar_mode:
            if isinstance(cfg.top_bar_x, int):
                cx, cy = self.clamp_position(cfg.top_bar_x, self.top_bar_y())
                self.move_to(cx, cy)
                if cx != cfg.top_bar_x:
                    cfg.top_bar_x = cx
                    self.pill.config_service.save(notify=False)
            else:
                self.reset_position()
            self.pill._update_env_visibility()
            return False

        if isinstance(cfg.widget_x, int) and isinstance(cfg.widget_y, int):
            cx, cy = self.clamp_position(cfg.widget_x, cfg.widget_y)
            self.move_to(cx, cy)
            if cx != cfg.widget_x or cy != cfg.widget_y:
                cfg.widget_x, cfg.widget_y = cx, cy
                self.pill.config_service.save(notify=False)
        else:
            self.reset_position()
        return False

    def apply_top_bar_preset(self, preset: str) -> None:
        geo, _ = self.get_monitor_metrics()
        if preset == "left":
            target_x = geo.x + int(geo.width * 0.28)
        elif preset == "center_right":
            target_x = geo.x + int(geo.width * 0.62)
        else:
            target_x = geo.x + int(geo.width * 0.74)

        if self.pill._top_bar_mode:
            nx, ny = self.clamp_position(target_x, self.top_bar_y())
            self.move_to(nx, ny)
            self.pill.config_service.config.top_bar_x = nx
        else:
            self.pill.config_service.config.top_bar_x = target_x
        self.pill.config_service.save(notify=False)
        if self.pill.popup_win.get_visible():
            GLib.idle_add(self.pill.popup_win._reposition_near_anchor)

    def reset_position(self) -> None:
        if self.pill._top_bar_mode:
            self.apply_top_bar_preset("right")
            return
        geo, panel_h = self.get_monitor_metrics()
        x = geo.x + geo.width - 190
        y = geo.y + panel_h + 4
        x, y = self.clamp_position(x, y)
        self.move_to(x, y)
        self.pill.config_service.config.widget_x = x
        self.pill.config_service.config.widget_y = y
        self.pill.config_service.save(notify=False)
        if self.pill.popup_win.get_visible():
            GLib.idle_add(self.pill.popup_win._reposition_near_anchor)

    def x11_to_logical(self, rx_px: int, ry_px: int) -> Tuple[int, int]:
        scale = max(1, self.pill.get_scale_factor())
        return (rx_px // scale, ry_px // scale)

    def hit_test_top_bar(self, lx: int, ly: int) -> bool:
        if self.pill._hidden_by_env or not self.pill.get_visible():
            return False
        geo, panel_h = self.get_monitor_metrics()
        px, py, pw, ph = self.get_screen_rect()
        top_edge = min(py, geo.y)
        bottom_edge = max(py + ph, geo.y + panel_h)
        return (px <= lx <= px + pw) and (top_edge <= ly <= bottom_edge)

    def set_raw_hover(self, hovered: bool) -> None:
        if hovered == self.pill._raw_hovered:
            return
        self.pill._raw_hovered = hovered
        self.pill.island_animator.set_hovered(hovered)

    def on_raw_button_press(self, button: int, rx_px: int, ry_px: int) -> None:
        lx, ly = self.x11_to_logical(rx_px, ry_px)
        if self.pill.popup_win.get_visible():
            if (
                self.pill.popup_win.allows_outside_dismiss
                and not self.pill.settings_panel.is_modal_open
                and (time.monotonic() - self.pill.popup_win._opened_at) >= 0.20
                and not self.pill.popup_win.contains_screen_point(lx, ly)
                and not self.hit_test_top_bar(lx, ly)
            ):
                self.pill.popup_win.animate_close()
                return
        if not self.hit_test_top_bar(lx, ly):
            return
        if button == 2 and self.pill.config_service.config.position_locked:
            return
        if button in (1, 2):
            self.pill._raw_dragging = True
            self.pill._raw_drag_button = button
            self.pill._raw_drag_moved = False
            self.pill._raw_drag_start_x = lx
            self.pill._raw_drag_start_y = ly
            self.pill._raw_win_start_x = self.pill._pos_x
        elif button == 3:
            if self.pill.popup_win.is_force_update_active:
                if not self.pill.popup_win.get_visible():
                    self.pill.popup_win.toggle_near(
                        self.pill,
                        self.pill._current_local_for_ui(),
                        self.pill.linked_state,
                    )
                return
            self.pill.history_win.hide()
            self.pill.popup_win.open_near(
                self.pill,
                self.pill._current_local_for_ui(),
                self.pill.linked_state,
                page="settings",
            )

    def finish_raw_drag(self, button: int) -> None:
        was_moved = self.pill._raw_drag_moved
        self.pill._raw_dragging = False
        self.pill._raw_drag_button = 0
        self.pill._raw_drag_moved = False
        if was_moved:
            self.pill.config_service.config.top_bar_x = self.pill._pos_x
            self.pill.config_service.save(notify=False)
        elif button == 1:
            self.pill.popup_win.toggle_near(
                self.pill, self.pill._current_local_for_ui(), self.pill.linked_state
            )

    def on_raw_motion(self, rx_px: int, ry_px: int, mask: int) -> None:
        lx, ly = self.x11_to_logical(rx_px, ry_px)
        self.set_raw_hover(self.hit_test_top_bar(lx, ly))
        if not self.pill._raw_dragging:
            return
        expected_mask = (
            BUTTON1_MASK if self.pill._raw_drag_button == 1 else BUTTON2_MASK
        )
        if (mask & expected_mask) == 0:
            self.finish_raw_drag(self.pill._raw_drag_button)
            return
        if self.pill.config_service.config.position_locked:
            return
        dx = lx - self.pill._raw_drag_start_x
        if abs(dx) > 6:
            self.pill._raw_drag_moved = True
            if self.pill.popup_win.get_visible():
                self.pill.popup_win.hide()
            nx, ny = self.clamp_position(
                self.pill._raw_win_start_x + dx, self.top_bar_y()
            )
            self.move_to(nx, ny)

    def on_raw_button_release(self, button: int, _rx_px: int, _ry_px: int) -> None:
        if not self.pill._raw_dragging or button != self.pill._raw_drag_button:
            return
        self.finish_raw_drag(button)

    def on_button_press(self, _widget, event) -> bool:
        self.pill._on_user_activity()
        if event.button == 1:
            self.pill._dragging = True
            self.pill._drag_moved = False
            self.pill._drag_start_x = event.x_root
            self.pill._drag_start_y = event.y_root
            self.pill._win_start_x, self.pill._win_start_y = self.pill.get_position()
            return True
        if event.button == 3:
            if self.pill.popup_win.is_force_update_active:
                if not self.pill.popup_win.get_visible():
                    self.pill.popup_win.toggle_near(
                        self.pill,
                        self.pill._current_local_for_ui(),
                        self.pill.linked_state,
                    )
                return True
            self.pill.history_win.hide()
            self.pill.popup_win.open_near(
                self.pill,
                self.pill._current_local_for_ui(),
                self.pill.linked_state,
                page="settings",
            )
            return True
        return False

    def on_motion(self, _widget, event) -> bool:
        self.pill._on_user_activity()
        if not self.pill._dragging or self.pill.config_service.config.position_locked:
            return False
        dx = int(event.x_root - self.pill._drag_start_x)
        dy = int(event.y_root - self.pill._drag_start_y)
        if abs(dx) > 4 or abs(dy) > 4:
            self.pill._drag_moved = True
            if self.pill.popup_win.get_visible():
                self.pill.popup_win.hide()
            nx, ny = self.clamp_position(
                self.pill._win_start_x + dx, self.pill._win_start_y + dy
            )
            self.move_to(nx, ny)
        return True

    def on_button_release(self, _widget, event) -> bool:
        if event.button == 1 and self.pill._dragging:
            self.pill._dragging = False
            if self.pill._drag_moved:
                x, y = self.pill.get_position()
                self.pill._pos_x, self.pill._pos_y = x, y
                self.pill.config_service.config.widget_x = x
                self.pill.config_service.config.widget_y = y
                self.pill.config_service.save(notify=False)
            else:
                self.pill.popup_win.toggle_near(
                    self.pill, self.pill._current_local_for_ui(), self.pill.linked_state
                )
            return True
        return False
