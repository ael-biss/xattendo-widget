"""Hover interaction and peek-animation controller for PopupWindow."""

import math
import time
from typing import Dict, Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk


class PopupHoverController:
    """Manages card hover hit-testing, cursor updates, and initial peek animation."""

    def __init__(self, popup) -> None:
        self.popup = popup
        self.card_boxes: Dict[str, Gtk.Box] = {}
        self.card_hovered: Dict[str, bool] = {
            "today": False,
            "period": False,
            "attendo": False,
        }
        self.peek_source_id: Optional[int] = None
        self._peek_start_mono: float = 0.0
        self._hand_cursor: Optional[Gdk.Cursor] = None

    def bind_hover_source(self, widget: Gtk.Widget) -> None:
        widget.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        widget.connect("enter-notify-event", self.on_child_pointer_event)
        widget.connect("motion-notify-event", self.on_child_pointer_event)
        widget.connect("leave-notify-event", self.on_child_pointer_event)

    def on_child_pointer_event(self, _widget, _event) -> bool:
        self.popup._update_hover_from_pointer()
        return False

    def on_window_pointer_event(self, _widget, _event) -> bool:
        self.popup._update_hover_from_pointer()
        return False

    def on_window_leave(self, _widget, event) -> bool:
        if (
            event is not None
            and event.window == self.popup.get_window()
            and event.detail != Gdk.NotifyType.INFERIOR
        ):
            self.reset_hover_states()
        else:
            self.popup._update_hover_from_pointer()
        return False

    def update_hover_at_point(self, px: float, py: float) -> Optional[str]:
        if self.popup._active_page != "overview":
            gdk_win = self.popup.get_window()
            if gdk_win is not None:
                gdk_win.set_cursor(None)
            return None
        hovered_card: Optional[str] = None
        for name, box in self.card_boxes.items():
            coords = box.translate_coordinates(self.popup, 0, 0)
            if coords is None:
                continue
            cx, cy = coords
            alloc = box.get_allocation()
            if cx <= px <= cx + alloc.width and cy <= py <= cy + alloc.height:
                hovered_card = name
                break

        for name in ("today", "period", "attendo"):
            self.set_card_hovered(name, name == hovered_card)

        # Track hovered day slot inside the week-days bar for live per-day breakdown
        day_idx: Optional[int] = None
        if hovered_card == "attendo":
            bar = self.popup.days_bar
            bar_coords = bar.translate_coordinates(self.popup, 0, 0)
            if bar_coords is not None:
                bx, by = bar_coords
                bar_alloc = bar.get_allocation()
                if (
                    bx <= px <= bx + bar_alloc.width
                    and by - 4 <= py <= by + bar_alloc.height + 4
                ):
                    day_idx = bar.index_at_x(px - bx)
        if self.popup.days_bar.set_hovered_index(day_idx):
            self.popup._render_attendo_card()

        gdk_win = self.popup.get_window()
        if gdk_win is not None:
            if hovered_card is not None:
                if self._hand_cursor is None:
                    self._hand_cursor = Gdk.Cursor.new_from_name(
                        self.popup.get_display(), "pointer"
                    )
                gdk_win.set_cursor(self._hand_cursor)
            else:
                gdk_win.set_cursor(None)
        return hovered_card

    def update_hover_from_pointer(self) -> bool:
        if not self.popup.get_visible():
            return False
        gdk_win = self.popup.get_window()
        if gdk_win is None:
            return False
        display = self.popup.get_display()
        seat = display.get_default_seat() if display is not None else None
        pointer = seat.get_pointer() if seat is not None else None
        if pointer is None:
            return False
        _win, px, py, _mask = gdk_win.get_device_position(pointer)
        self.update_hover_at_point(px, py)
        return False

    def wrap_hover_card(self, card_name: str, card_box: Gtk.Box) -> Gtk.EventBox:
        card_box.get_style_context().add_class("xattendo-hover-card")
        self.card_boxes[card_name] = card_box

        ev = Gtk.EventBox()
        ev.set_visible_window(False)
        self.bind_hover_source(ev)
        ev.add(card_box)
        return ev

    def set_card_hovered(self, card_name: str, hovered: bool) -> None:
        if card_name not in self.card_hovered:
            return
        val = bool(hovered)
        if val:
            self.stop_peek_animation()
        if self.card_hovered[card_name] == val:
            return
        self.card_hovered[card_name] = val

        box = self.card_boxes.get(card_name)
        if box is not None:
            ctx = box.get_style_context()
            if val:
                ctx.add_class("hovered")
            else:
                ctx.remove_class("hovered")

        if card_name == "today":
            self.popup.daily_progress.set_hovered(val)
            self.popup._render_today_card()
        elif card_name == "period":
            self.popup.period_progress.set_hovered(val)
            self.popup._render_period_card()
        elif card_name == "attendo":
            self.popup.days_bar.set_show_labels(val)
            self.popup._render_attendo_card()

    def stop_peek_animation(self) -> None:
        if self.peek_source_id is not None:
            GLib.source_remove(self.peek_source_id)
            self.peek_source_id = None
        box = self.card_boxes.get("today")
        if box is not None:
            box.get_style_context().remove_class("peek")
        self.popup.daily_progress.set_peek_alpha(0.0)

    def start_peek_animation(self) -> None:
        self.stop_peek_animation()
        if (
            self.popup._active_page != "overview"
            or self.popup.is_force_update_active
            or any(self.card_hovered.values())
        ):
            return
        box = self.card_boxes.get("today")
        if box is not None:
            box.get_style_context().add_class("peek")
        self._peek_start_mono = time.monotonic()
        self.popup.daily_progress.set_peek_alpha(0.25)
        self.peek_source_id = GLib.timeout_add(30, self._on_peek_step)

    def _on_peek_step(self) -> bool:
        if not self.popup.get_visible() or any(self.card_hovered.values()):
            self.stop_peek_animation()
            return False
        progress = (time.monotonic() - self._peek_start_mono) / 0.36
        if progress >= 1.0:
            self.stop_peek_animation()
            return False
        alpha = math.sin(math.pi * progress)
        self.popup.daily_progress.set_peek_alpha(alpha)
        return True

    def reset_hover_states(self) -> None:
        for name in ("today", "period", "attendo"):
            self.set_card_hovered(name, False)
        gdk_win = self.popup.get_window()
        if gdk_win is not None:
            gdk_win.set_cursor(None)
