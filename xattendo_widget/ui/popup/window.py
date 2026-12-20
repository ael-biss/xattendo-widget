"""Minimalist 42 Logtime-style dark card popup with hover-interactive Overview cards & Settings nav."""

import time
from typing import Any, Callable, Dict, Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from xattendo_widget.constants import ATTENDO_LOGIN_URL
from xattendo_widget.i18n import tr
from xattendo_widget.models import LinkedAccountsState, LocalTrackerSnapshot
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.update_service import UpdateInfo, UpdateService
from xattendo_widget.ui.popup.animator import PopupIslandAnimator
from xattendo_widget.ui.popup.cards import (
    render_attendo_card,
    render_period_card,
    render_today_card,
    set_hover_badge,
)
from xattendo_widget.ui.popup.content import apply_popup_language, update_popup_content
from xattendo_widget.ui.popup.hover import PopupHoverController
from xattendo_widget.ui.popup.pages import build_popup_chrome
from xattendo_widget.ui.popup.update_flow import (
    on_update_applied,
    set_pending_update,
    start_update,
    trigger_restart,
)
from xattendo_widget.ui.settings_window import SettingsPanel
from xattendo_widget.ui.styles import enable_rgba


class PopupWindow(Gtk.Window):
    def __init__(
        self,
        config_service: ConfigService,
        on_open_settings: Optional[Callable[[], None]] = None,
        on_open_history: Optional[Callable[[], None]] = None,
        on_open_url: Optional[Callable[[str], None]] = None,
        on_refresh: Optional[Callable[[], None]] = None,
        on_reload: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
        on_open_web_login: Optional[Callable[[str], None]] = None,
        update_service: Optional[UpdateService] = None,
        on_restart_after_update: Optional[Callable[[], None]] = None,
        settings_panel: Optional[SettingsPanel] = None,
        on_dismiss_calibration: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config_service = config_service
        self.on_open_settings = on_open_settings
        self.on_open_history = on_open_history
        self.on_open_url = on_open_url or (lambda _url: None)
        self.on_refresh = on_refresh or (lambda: None)
        self.on_reload = on_reload
        self.on_quit = on_quit
        self.on_open_web_login = on_open_web_login
        self.update_service = update_service
        self.on_restart_after_update = on_restart_after_update
        self.settings_panel = settings_panel
        self.on_dismiss_calibration = on_dismiss_calibration
        self._opened_at: float = 0.0
        self._active_page: str = "overview"
        self._pending_update: Optional[UpdateInfo] = None
        self._updating: bool = False
        self._anchor_window: Optional[Gtk.Window] = None
        self._last_local: Optional[LocalTrackerSnapshot] = None
        self._last_linked: Optional[LinkedAccountsState] = None

        self.hover = PopupHoverController(self)
        self.animator = PopupIslandAnimator(self)
        self._render_state: Optional[Dict[str, Any]] = None

        self.get_style_context().add_class("xattendo-transparent")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_resizable(False)
        self.stick()
        enable_rgba(self)

        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        self.connect("key-press-event", self._on_key_press)
        self.connect("focus-out-event", self._on_focus_out)
        self.connect("motion-notify-event", self._on_window_pointer_event)
        self.connect("enter-notify-event", self._on_window_pointer_event)
        self.connect("leave-notify-event", self._on_window_leave)
        self.connect(
            "destroy",
            lambda *_: (self.animator.cancel(reset_opacity=False), self._stop_peek_animation()),
        )

        build_popup_chrome(self)

        self._update_nav_buttons()
        self.apply_language(self.config_service.config.language)

    @property
    def _card_boxes(self):
        return self.hover.card_boxes

    @property
    def _card_hovered(self):
        return self.hover.card_hovered

    @property
    def _peek_source_id(self):
        return self.hover.peek_source_id

    def _bind_hover_source(self, widget: Gtk.Widget) -> None:
        self.hover.bind_hover_source(widget)

    def _on_window_pointer_event(self, widget, event) -> bool:
        return self.hover.on_window_pointer_event(widget, event)

    def _on_window_leave(self, widget, event) -> bool:
        return self.hover.on_window_leave(widget, event)

    def _update_hover_at_point(self, px: float, py: float):
        return self.hover.update_hover_at_point(px, py)

    def _update_hover_from_pointer(self) -> bool:
        return self.hover.update_hover_from_pointer()

    def _wrap_hover_card(self, card_name: str, card_box: Gtk.Box) -> Gtk.EventBox:
        return self.hover.wrap_hover_card(card_name, card_box)

    def set_card_hovered(self, card_name: str, hovered: bool) -> None:
        self.hover.set_card_hovered(card_name, hovered)

    def _stop_peek_animation(self) -> None:
        self.hover.stop_peek_animation()

    def _start_peek_animation(self) -> None:
        self.hover.start_peek_animation()

    def _reset_hover_states(self) -> None:
        self.hover.reset_hover_states()

    def animate_close(self) -> None:
        self._stop_peek_animation()
        self.animator.animate_close()

    def hide(self) -> None:
        self.animator.notify_hidden()
        self._stop_peek_animation()
        self._reset_hover_states()
        if self._active_page == "settings" and not self.is_force_update_active:
            self._active_page = "overview"
            self.card.set_size_request(360, -1)
            self.main_header_wrap.show()
            self.stack.set_visible_child_name("overview")
            self._update_nav_buttons()
        super().hide()

    def _lang(self) -> str:
        return self.config_service.config.language

    @property
    def is_force_update_active(self) -> bool:
        return bool(self._pending_update and self._pending_update.mandatory)

    @property
    def allows_outside_dismiss(self) -> bool:
        return self._active_page != "settings"

    def _switch_page(self, page_name: str) -> None:
        if self.is_force_update_active and page_name != "update":
            return
        if page_name == "settings" and self.settings_panel is None:
            return
        prev_w = 460 if self._active_page == "settings" else 360
        self._active_page = page_name
        if page_name == "settings" and self.settings_panel is not None:
            self._stop_peek_animation()
            self._reset_hover_states()
            self.main_header_wrap.hide()
            self.settings_panel.sync_and_reset(
                linked=self._last_linked, local=self._last_local
            )
            target_w = 460
            self.settings_panel.show_all()
            self.settings_panel._refresh_goals_ui()
            self.settings_panel._refresh_idle_flash_ui(
                self.settings_panel.idle_flash_switch.get_active()
            )
            self.settings_panel._refresh_sound_status_ui(
                self.settings_panel.sound_switch.get_active()
            )
            self.stack.set_visible_child_name("settings")
        else:
            self.main_header_wrap.show()
            target_w = 360
            self.stack.set_visible_child_name(page_name)
            if page_name == "overview" and self._last_local is not None:
                self.update_content(self._last_local, self._last_linked)
        self._update_nav_buttons()
        if self.get_visible() and prev_w != target_w:
            self.animator.animate_width_morph(prev_w, target_w)
        else:
            self.card.set_size_request(target_w, -1)
            if self.get_visible():
                self.resize(1, 1)
                GLib.idle_add(self._reposition_near_anchor)

    def set_pending_update(self, info: Optional[UpdateInfo]) -> None:
        set_pending_update(self, info)

    def _start_update(self) -> None:
        start_update(self)

    def _on_update_applied(self, ok: bool, err: str) -> None:
        on_update_applied(self, ok, err)

    def _trigger_restart(self) -> None:
        trigger_restart(self)

    def _update_nav_buttons(self) -> None:
        ctx = self.settings_icon_btn.get_style_context()
        if self._active_page == "settings":
            ctx.add_class("pinned")
        else:
            ctx.remove_class("pinned")

    def apply_language(self, lang: str) -> None:
        apply_popup_language(self, lang)

    def _open_link(self, target: str, fallback_url: str) -> None:
        self.hide()
        if self.on_open_web_login is not None:
            self.on_open_web_login(target)
        else:
            self.on_open_url(fallback_url)

    def _on_calibration_banner_action(self) -> None:
        if self._last_local and self._last_local.calibration_ready_to_snapshot:
            if self._last_linked and self._last_linked.attendo_linked:
                self.on_refresh()
            else:
                self._open_link("attendo", ATTENDO_LOGIN_URL)
            return
        if self.on_dismiss_calibration is not None:
            self.on_dismiss_calibration()
        self.calibration_banner_box.hide()

    def contains_screen_point(self, lx: int, ly: int) -> bool:
        if not self.get_visible():
            return False
        gdk_win = self.get_window()
        if gdk_win is not None:
            rect = gdk_win.get_frame_extents()
            return (rect.x <= lx <= rect.x + rect.width) and (
                rect.y <= ly <= rect.y + rect.height
            )
        px, py = self.get_position()
        pw, ph = self.get_size()
        return (px <= lx <= px + pw) and (py <= ly <= py + ph)

    def _on_pin_clicked(self, _btn: Gtk.Button) -> None:
        self.config_service.config.position_locked = (
            not self.config_service.config.position_locked
        )
        self.config_service.save(notify=True)
        self._update_pin_button()

    def _update_pin_button(self) -> None:
        pinned = self.config_service.config.position_locked
        lang = self._lang()
        self.pin_icon_btn.set_tooltip_text(
            tr(lang, "unpin_btn" if pinned else "pin_btn")
        )
        self.pin_icon.set_active(pinned)
        ctx = self.pin_icon_btn.get_style_context()
        if pinned:
            ctx.add_class("pinned")
        else:
            ctx.remove_class("pinned")

    def _on_focus_out(self, _widget, _event) -> bool:
        if not self.get_visible() or (time.monotonic() - self._opened_at) < 0.15:
            return False
        if not self.allows_outside_dismiss:
            return False
        if self.settings_panel is not None and self.settings_panel.is_modal_open:
            return False
        self.hide()
        return False

    def _on_key_press(self, _widget, event) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self.animate_close()
            return True
        return False

    def _on_settings_clicked(self, _btn: Gtk.Button) -> None:
        if self.is_force_update_active:
            return
        if self.settings_panel is not None:
            self._switch_page("settings")
        elif self.on_open_settings is not None:
            self.hide()
            self.on_open_settings()

    @staticmethod
    def _set_hover_badge(self, lbl: Gtk.Label, text: str, badge_class: str) -> None:
        set_hover_badge(lbl, text, badge_class)

    def _render_today_card(self) -> None:
        render_today_card(self)

    def _render_period_card(self) -> None:
        render_period_card(self)

    def _render_attendo_card(self) -> None:
        render_attendo_card(self)

    def update_content(
        self,
        local: Optional[LocalTrackerSnapshot],
        linked: Optional[LinkedAccountsState],
        daily_done_at: Optional[str] = None,
    ) -> None:
        update_popup_content(self, local, linked, daily_done_at=daily_done_at)

    def position_near(self, anchor_window: Gtk.Window) -> Tuple[int, int, bool]:
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geo = monitor.get_geometry()
        wa = monitor.get_workarea()
        panel_bottom = wa.y if wa.y > geo.y else geo.y + 28

        if hasattr(anchor_window, "get_screen_rect"):
            px, py, pw, ph = anchor_window.get_screen_rect()
        else:
            px, py = anchor_window.get_position()
            pw, ph = anchor_window.get_size()
        _min_req, nat_req = self.get_preferred_size()
        cur_w, cur_h = self.get_size()
        mw = (
            max(cur_w, nat_req.width)
            if self._active_page == "settings"
            else min(cur_w, max(360, nat_req.width))
        )
        mh = max(cur_h, nat_req.height)

        centered_x = px + (pw - mw) // 2
        target_x = max(geo.x + 8, min(centered_x, geo.x + geo.width - mw - 8))
        target_y = max(panel_bottom + 2, py + ph + 2)
        opening_below = True
        if target_y + mh > geo.y + geo.height - 8:
            target_y = max(panel_bottom + 2, py - mh - 2)
            opening_below = False
        self.move(target_x, target_y)
        return (target_x, target_y, opening_below)

    def _reposition_near_anchor(self) -> bool:
        if self.get_visible() and self._anchor_window is not None:
            self.position_near(self._anchor_window)
        return False

    def open_near(
        self,
        anchor_window: Gtk.Window,
        local: Optional[LocalTrackerSnapshot],
        linked: Optional[LinkedAccountsState],
        page: str = "overview",
    ) -> None:
        self._anchor_window = anchor_window
        self._last_local = local
        self._last_linked = linked
        self._reset_hover_states()
        self.update_content(local, linked)
        self._opened_at = time.monotonic()

        target_page = "update" if self.is_force_update_active else page
        self._switch_page(target_page)
        self.show_all()
        if target_page == "settings" and self.settings_panel is not None:
            self.main_header_wrap.hide()
            self.settings_panel._refresh_goals_ui()
            self.settings_panel._refresh_idle_flash_ui(
                self.settings_panel.idle_flash_switch.get_active()
            )
            self.settings_panel._refresh_sound_status_ui(
                self.settings_panel.sound_switch.get_active()
            )
        else:
            self.main_header_wrap.show()
            self.update_content(local, linked)
        self.resize(1, 1)
        tx, ty, opening_below = self.position_near(anchor_window)
        self.animator.animate_open(tx, ty, opening_below=opening_below)
        self.present()
        if target_page == "overview":
            self.daily_progress.animate_from_zero()
            self.period_progress.animate_from_zero()
            self._start_peek_animation()
            GLib.idle_add(self._update_hover_from_pointer)

    def toggle_near(
        self,
        anchor_window: Gtk.Window,
        local: Optional[LocalTrackerSnapshot],
        linked: Optional[LinkedAccountsState],
    ) -> None:
        if self.get_visible() and not self.animator.is_closing:
            self.animate_close()
            return
        self.open_near(anchor_window, local, linked, page="overview")
