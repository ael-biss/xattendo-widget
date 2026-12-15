"""Minimalist 42 Logtime-style dark card popup with hover-interactive Overview cards & Settings nav."""

import datetime
import math
import time
from typing import Any, Callable, Dict, Optional

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

from xattendo_widget import __version__
from xattendo_widget.constants import ATTENDO_LOGIN_URL
from xattendo_widget.core.calculator import (
    calculate_daily_average_target,
    campus_now,
    compute_current_period_day,
    compute_effective_today_metrics,
    compute_period_skipped_indices,
    format_compact_hours,
    format_eta_clock,
    format_hm,
    format_hms,
    merge_period_progress,
    resolve_effective_period_target,
)
from xattendo_widget.i18n import format_short_date, is_rtl, tr
from xattendo_widget.models import LinkedAccountsState, LocalTrackerSnapshot
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.update_service import UpdateInfo, UpdateService
from xattendo_widget.ui.popup.hover import PopupHoverController
from xattendo_widget.ui.popup.cards import (
    render_attendo_card,
    render_period_card,
    render_today_card,
    set_hover_badge,
)
from xattendo_widget.ui.popup.content import apply_popup_language, update_popup_content
from xattendo_widget.ui.ring_widget import CountedDaysBar, HeaderIcon, HoverProgressBar
from xattendo_widget.ui.settings_window import SettingsPanel
from xattendo_widget.ui.styles import apply_rtl_layout, enable_rgba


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
        self._opened_at: float = 0.0
        self._active_page: str = 'overview'
        self._pending_update: Optional[UpdateInfo] = None
        self._updating: bool = False
        self._anchor_window: Optional[Gtk.Window] = None
        self._last_local: Optional[LocalTrackerSnapshot] = None
        self._last_linked: Optional[LinkedAccountsState] = None

        self.hover = PopupHoverController(self)
        self._render_state: Optional[Dict[str, Any]] = None

        self.get_style_context().add_class('xattendo-transparent')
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
        self.connect('key-press-event', self._on_key_press)
        self.connect('focus-out-event', self._on_focus_out)
        self.connect('motion-notify-event', self._on_window_pointer_event)
        self.connect('enter-notify-event', self._on_window_pointer_event)
        self.connect('leave-notify-event', self._on_window_leave)
        self.connect('destroy', lambda *_: self._stop_peek_animation())

        self.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.card.get_style_context().add_class('xattendo-card')
        self.card.set_size_request(360, -1)
        self.add(self.card)

        # 1. Main Header (shown on Overview & Update; swapped for Settings header on Settings)
        self.main_header_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.main_header_wrap.set_no_show_all(True)
        self.main_header_wrap.set_margin_start(15)
        self.main_header_wrap.set_margin_end(15)
        self.main_header_wrap.set_margin_top(15)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
        badge_42 = Gtk.Label(label='42')
        badge_42.get_style_context().add_class('xattendo-badge-42')
        badge_42.set_valign(Gtk.Align.CENTER)
        header.pack_start(badge_42, False, False, 0)

        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.title_lbl = Gtk.Label(xalign=0)
        self.title_lbl.get_style_context().add_class('xattendo-title')
        self.version_lbl = Gtk.Label(label=f'v{__version__}')
        self.version_lbl.set_direction(Gtk.TextDirection.LTR)
        self.version_lbl.set_valign(Gtk.Align.CENTER)
        self.version_lbl.get_style_context().add_class('xattendo-version-tag')
        title_row.pack_start(self.title_lbl, False, False, 0)
        title_row.pack_start(self.version_lbl, False, False, 0)

        self.sub_lbl = Gtk.Label(label='—', xalign=0)
        self.sub_lbl.set_direction(Gtk.TextDirection.LTR)
        self.sub_lbl.get_style_context().add_class('xattendo-subtitle')
        title_col.pack_start(title_row, False, False, 0)
        title_col.pack_start(self.sub_lbl, False, False, 0)
        header.pack_start(title_col, True, True, 0)

        self.refresh_icon = HeaderIcon('refresh', size=15)
        self.refresh_icon_btn = Gtk.Button()
        self.refresh_icon_btn.add(self.refresh_icon)
        self.refresh_icon_btn.get_style_context().add_class('xattendo-header-icon-btn')
        self.refresh_icon_btn.set_valign(Gtk.Align.CENTER)
        self.refresh_icon_btn.connect('clicked', lambda *_: self.on_refresh())
        header.pack_end(self.refresh_icon_btn, False, False, 0)

        self.pin_icon = HeaderIcon('pin', size=15)
        self.pin_icon_btn = Gtk.Button()
        self.pin_icon_btn.add(self.pin_icon)
        self.pin_icon_btn.get_style_context().add_class('xattendo-header-icon-btn')
        self.pin_icon_btn.set_valign(Gtk.Align.CENTER)
        self.pin_icon_btn.connect('clicked', self._on_pin_clicked)
        header.pack_end(self.pin_icon_btn, False, False, 0)

        self.status_pill = Gtk.Label(label='● Active')
        self.status_pill.get_style_context().add_class('xattendo-status-pill')
        self.status_pill.set_valign(Gtk.Align.CENTER)
        header.pack_end(self.status_pill, False, False, 2)

        self.main_header_wrap.pack_start(header, False, False, 0)
        header.show_all()
        self.card.pack_start(self.main_header_wrap, False, False, 0)

        # 2. Content Stack: 'overview' | 'settings' | 'update'
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.stack.set_hhomogeneous(False)
        self.stack.set_vhomogeneous(False)

        overview_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        overview_wrap.set_margin_start(15)
        overview_wrap.set_margin_end(15)
        overview_wrap.set_margin_top(11)
        overview_wrap.set_margin_bottom(12)
        overview_wrap.pack_start(self._build_overview_page(), True, True, 0)
        self.stack.add_named(overview_wrap, 'overview')

        if self.settings_panel is not None:
            self.settings_panel.on_close_panel = lambda: self._switch_page('overview')
            self.settings_panel.on_hide_host = self.hide
            self.settings_panel._get_parent_window_cb = lambda: self
            self.settings_panel._host_open_cb = lambda lnk, loc: self.open_near(
                self._anchor_window or self, loc, lnk, page='settings'
            )
            self.settings_panel._host_close_cb = lambda: (
                self._switch_page('overview') if self._active_page == 'settings' else self.hide()
            )
            self.settings_panel._host_visible_cb = lambda: (
                self.get_visible() and self._active_page == 'settings'
            )
            self.settings_panel._host_contains_cb = self.contains_screen_point
            self.stack.add_named(self.settings_panel, 'settings')

        update_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        update_wrap.set_margin_start(15)
        update_wrap.set_margin_end(15)
        update_wrap.set_margin_top(11)
        update_wrap.set_margin_bottom(12)
        update_wrap.pack_start(self._build_update_page(), True, True, 0)
        self.stack.add_named(update_wrap, 'update')

        self.card.pack_start(self.stack, True, True, 0)

        # 3. Bottom Tab Navigation Bar: Overview | Settings
        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        nav.set_homogeneous(True)
        nav.get_style_context().add_class('xattendo-bottom-nav')

        self.nav_overview_btn = Gtk.Button()
        self.nav_overview_btn.get_style_context().add_class('xattendo-nav-btn')
        self.nav_overview_btn.connect('clicked', lambda *_: self._switch_page('overview'))

        self.nav_settings_btn = Gtk.Button()
        self.nav_settings_btn.get_style_context().add_class('xattendo-nav-btn')
        self.nav_settings_btn.connect('clicked', self._on_settings_clicked)

        nav.pack_start(self.nav_overview_btn, True, True, 0)
        nav.pack_start(self.nav_settings_btn, True, True, 0)
        self.card.pack_end(nav, False, False, 0)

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

    def hide(self) -> None:
        self._stop_peek_animation()
        self._reset_hover_states()
        if self._active_page == 'settings' and not self.is_force_update_active:
            self._active_page = 'overview'
            self.card.set_size_request(360, -1)
            self.main_header_wrap.show()
            self.stack.set_visible_child_name('overview')
            self._update_nav_buttons()
        super().hide()

    def _build_overview_page(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        # Optional Update Banner (shown only when non-mandatory update is available)
        self.update_banner_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.update_banner_box.get_style_context().add_class('xattendo-update-banner')
        self.update_banner_box.set_no_show_all(True)
        self.update_banner_lbl = Gtk.Label(xalign=0)
        self.update_banner_lbl.get_style_context().add_class('xattendo-field-label')
        self.update_banner_btn = Gtk.Button()
        self.update_banner_btn.get_style_context().add_class('xattendo-btn-primary')
        self.update_banner_btn.connect('clicked', lambda *_: self._start_update())
        self.update_banner_box.pack_start(self.update_banner_lbl, True, True, 0)
        self.update_banner_box.pack_end(self.update_banner_btn, False, False, 0)
        page.pack_start(self.update_banner_box, False, False, 0)

        # Current Day Strip: ● Saturday, Nov 28   [Day 4 of 7]
        today_strip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        today_strip.get_style_context().add_class('xattendo-today-strip')
        self.today_dot_lbl = Gtk.Label(label='●')
        self.today_dot_lbl.get_style_context().add_class('xattendo-today-dot')
        self.today_dot_lbl.set_valign(Gtk.Align.CENTER)
        self.today_date_lbl = Gtk.Label(label='—', xalign=0)
        self.today_date_lbl.get_style_context().add_class('xattendo-today-date')
        self.today_day_pill = Gtk.Label(label='', xalign=1)
        self.today_day_pill.get_style_context().add_class('xattendo-day-pill')
        self.today_day_pill.set_valign(Gtk.Align.CENTER)
        today_strip.pack_start(self.today_dot_lbl, False, False, 0)
        today_strip.pack_start(self.today_date_lbl, True, True, 0)
        today_strip.pack_end(self.today_day_pill, False, False, 0)
        page.pack_start(today_strip, False, False, 0)

        # Card 1: Today's active time (hover reveals live HMS, remaining left, Done at HH:MM)
        today_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        t_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.hero_title_lbl = Gtk.Label(xalign=0)
        self.hero_title_lbl.get_style_context().add_class('xattendo-panel-label')
        self.today_right_lbl = Gtk.Label(label='0%', xalign=1)
        self.today_right_lbl.set_direction(Gtk.TextDirection.LTR)
        self.today_right_lbl.get_style_context().add_class('xattendo-pct-pill')
        t_top.pack_start(self.hero_title_lbl, True, True, 0)
        t_top.pack_end(self.today_right_lbl, False, False, 0)
        today_card.pack_start(t_top, False, False, 0)

        self.daily_progress = HoverProgressBar()
        self._bind_hover_source(self.daily_progress)
        today_card.pack_start(self.daily_progress, False, False, 0)

        t_foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        t_foot.get_style_context().add_class('xattendo-card-bottom-row')
        self.today_bottom_lbl = Gtk.Label(label='0m', xalign=0)
        self.today_bottom_lbl.set_direction(Gtk.TextDirection.LTR)
        self.today_bottom_lbl.get_style_context().add_class('xattendo-card-primary-val')
        self.today_hover_badge = Gtk.Label(label='', xalign=1)
        self.today_hover_badge.set_direction(Gtk.TextDirection.LTR)
        self.today_hover_badge.set_no_show_all(True)
        self.today_hover_badge.set_valign(Gtk.Align.CENTER)

        self.today_locked_badge = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.today_locked_badge.get_style_context().add_class('xattendo-locked-pill')
        self.today_locked_badge.set_direction(Gtk.TextDirection.LTR)
        self.today_locked_badge.set_no_show_all(True)
        self.today_locked_badge.set_valign(Gtk.Align.CENTER)
        self.today_locked_icon = HeaderIcon('lock', size=11)
        self.today_locked_lbl = Gtk.Label(label='', xalign=0)
        self.today_locked_lbl.set_direction(Gtk.TextDirection.LTR)
        self.today_locked_lbl.get_style_context().add_class('xattendo-locked-pill-text')
        self.today_locked_badge.pack_start(self.today_locked_icon, False, False, 0)
        self.today_locked_badge.pack_start(self.today_locked_lbl, False, False, 0)

        t_foot.pack_start(self.today_bottom_lbl, True, True, 0)
        t_foot.pack_end(self.today_hover_badge, False, False, 0)
        t_foot.pack_end(self.today_locked_badge, False, False, 0)
        today_card.pack_start(t_foot, False, False, 0)

        page.pack_start(self._wrap_hover_card('today', today_card), False, False, 0)

        # Card 2: Attendo period (hover reveals days left, hours left, ~Xh Ym / day)
        period_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        p_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.period_range_lbl = Gtk.Label(xalign=0)
        self.period_range_lbl.get_style_context().add_class('xattendo-panel-label')
        self.period_right_lbl = Gtk.Label(label='0%', xalign=1)
        self.period_right_lbl.set_direction(Gtk.TextDirection.LTR)
        self.period_right_lbl.get_style_context().add_class('xattendo-pct-pill')
        p_top.pack_start(self.period_range_lbl, True, True, 0)
        p_top.pack_end(self.period_right_lbl, False, False, 0)
        period_card.pack_start(p_top, False, False, 0)

        self.period_progress = HoverProgressBar()
        self._bind_hover_source(self.period_progress)
        period_card.pack_start(self.period_progress, False, False, 0)

        p_foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        p_foot.get_style_context().add_class('xattendo-card-bottom-row')
        self.period_bottom_lbl = Gtk.Label(label='0m of 30h', xalign=0)
        self.period_bottom_lbl.set_direction(Gtk.TextDirection.LTR)
        self.period_bottom_lbl.get_style_context().add_class('xattendo-card-primary-val')
        self.period_hover_badge = Gtk.Label(label='', xalign=1)
        self.period_hover_badge.set_direction(Gtk.TextDirection.LTR)
        self.period_hover_badge.set_no_show_all(True)
        self.period_hover_badge.set_valign(Gtk.Align.CENTER)
        p_foot.pack_start(self.period_bottom_lbl, True, True, 0)
        p_foot.pack_end(self.period_hover_badge, False, False, 0)
        period_card.pack_start(p_foot, False, False, 0)

        page.pack_start(self._wrap_hover_card('period', period_card), False, False, 0)

        # Card 3: 1337 Attendo · this week (hover reveals weekday initials & days to go)
        attendo_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        a_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.attendo_title_lbl = Gtk.Label(xalign=0)
        self.attendo_title_lbl.get_style_context().add_class('xattendo-panel-label')
        self.attendo_days_lbl = Gtk.Label(label='', xalign=1)
        self.attendo_days_lbl.set_direction(Gtk.TextDirection.LTR)
        self.attendo_days_lbl.get_style_context().add_class('xattendo-card-meta')
        self.attendo_link_btn = Gtk.Button(label='Link ↗')
        self.attendo_link_btn.get_style_context().add_class('xattendo-link-btn')
        self.attendo_link_btn.set_no_show_all(True)
        self.attendo_link_btn.connect('clicked', lambda *_: self._open_link('attendo', ATTENDO_LOGIN_URL))
        self._bind_hover_source(self.attendo_link_btn)
        a_top.pack_start(self.attendo_title_lbl, True, True, 0)
        a_top.pack_end(self.attendo_link_btn, False, False, 0)
        a_top.pack_end(self.attendo_days_lbl, False, False, 0)
        attendo_card.pack_start(a_top, False, False, 0)

        self.attendo_val_lbl = Gtk.Label(label='—', xalign=0)
        self.attendo_val_lbl.set_direction(Gtk.TextDirection.LTR)
        self.attendo_val_lbl.get_style_context().add_class('xattendo-big-metric')
        attendo_card.pack_start(self.attendo_val_lbl, False, False, 0)

        self.days_bar = CountedDaysBar(show_labels=False)
        self._bind_hover_source(self.days_bar)
        attendo_card.pack_start(self.days_bar, False, False, 0)

        page.pack_start(self._wrap_hover_card('attendo', attendo_card), False, False, 0)

        return page

    def _build_update_page(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
        card.get_style_context().add_class('xattendo-update-card')

        icon = HeaderIcon('update', size=28)
        icon.set_halign(Gtk.Align.CENTER)
        icon.get_style_context().add_class('xattendo-stat-cyan')
        card.pack_start(icon, False, False, 2)

        self.update_req_title_lbl = Gtk.Label()
        self.update_req_title_lbl.set_halign(Gtk.Align.CENTER)
        self.update_req_title_lbl.get_style_context().add_class('xattendo-title')
        card.pack_start(self.update_req_title_lbl, False, False, 0)

        self.update_req_ver_pill = Gtk.Label(label=f'v{__version__}')
        self.update_req_ver_pill.set_direction(Gtk.TextDirection.LTR)
        self.update_req_ver_pill.set_halign(Gtk.Align.CENTER)
        self.update_req_ver_pill.get_style_context().add_class('xattendo-update-version-pill')
        card.pack_start(self.update_req_ver_pill, False, False, 0)

        self.update_req_desc_lbl = Gtk.Label()
        self.update_req_desc_lbl.set_line_wrap(True)
        self.update_req_desc_lbl.set_max_width_chars(38)
        self.update_req_desc_lbl.set_justify(Gtk.Justification.CENTER)
        self.update_req_desc_lbl.get_style_context().add_class('xattendo-hint')
        card.pack_start(self.update_req_desc_lbl, False, False, 0)

        self.update_notes_lbl = Gtk.Label(xalign=0)
        self.update_notes_lbl.set_line_wrap(True)
        self.update_notes_lbl.set_max_width_chars(38)
        self.update_notes_lbl.set_no_show_all(True)
        self.update_notes_lbl.get_style_context().add_class('xattendo-update-notes')
        card.pack_start(self.update_notes_lbl, False, False, 0)

        self.update_err_lbl = Gtk.Label()
        self.update_err_lbl.set_line_wrap(True)
        self.update_err_lbl.set_max_width_chars(38)
        self.update_err_lbl.set_justify(Gtk.Justification.CENTER)
        self.update_err_lbl.set_no_show_all(True)
        self.update_err_lbl.get_style_context().add_class('xattendo-update-error')
        card.pack_start(self.update_err_lbl, False, False, 0)

        self.force_update_btn = Gtk.Button()
        self.force_update_btn.get_style_context().add_class('xattendo-btn-primary')
        self.force_update_btn.connect('clicked', lambda *_: self._start_update())
        card.pack_start(self.force_update_btn, False, False, 4)

        page.pack_start(card, True, True, 0)
        return page

    def _lang(self) -> str:
        return self.config_service.config.language

    @property
    def is_force_update_active(self) -> bool:
        return bool(self._pending_update and self._pending_update.mandatory)

    @property
    def allows_outside_dismiss(self) -> bool:
        return self._active_page != 'settings'

    def _switch_page(self, page_name: str) -> None:
        if self.is_force_update_active and page_name != 'update':
            return
        if page_name == 'settings' and self.settings_panel is None:
            return
        self._active_page = page_name
        if page_name == 'settings' and self.settings_panel is not None:
            self._stop_peek_animation()
            self._reset_hover_states()
            self.main_header_wrap.hide()
            self.settings_panel.sync_and_reset(linked=self._last_linked, local=self._last_local)
            self.card.set_size_request(460, -1)
            self.settings_panel.show_all()
            self.settings_panel._refresh_goals_ui()
            self.settings_panel._refresh_idle_flash_ui(self.settings_panel.idle_flash_switch.get_active())
            self.settings_panel._refresh_sound_status_ui(self.settings_panel.sound_switch.get_active())
            self.stack.set_visible_child_name('settings')
        else:
            self.main_header_wrap.show()
            self.card.set_size_request(360, -1)
            self.stack.set_visible_child_name(page_name)
            if page_name == 'overview' and self._last_local is not None:
                self.update_content(self._last_local, self._last_linked)
        self._update_nav_buttons()
        if self.get_visible():
            self.resize(1, 1)
            GLib.idle_add(self._reposition_near_anchor)

    def set_pending_update(self, info: Optional[UpdateInfo]) -> None:
        self._pending_update = info
        mandatory = bool(info and info.mandatory)
        for btn in (self.nav_overview_btn, self.nav_settings_btn):
            btn.set_sensitive(not mandatory)

        if info is None:
            self.update_banner_box.hide()
            if self._active_page == 'update':
                self._switch_page('overview')
            return

        lang = self._lang()
        ver = info.version.lstrip('vV')
        if mandatory:
            self.update_banner_box.hide()
            self.update_req_ver_pill.set_text(f'v{__version__} → v{ver}')
            if info.notes:
                self.update_notes_lbl.set_text(info.notes)
                self.update_notes_lbl.show()
            else:
                self.update_notes_lbl.hide()
            if not self._updating:
                self.force_update_btn.set_label(tr(lang, 'update_now_btn', version=f'v{ver}'))
                self.force_update_btn.set_sensitive(True)
            self._active_page = 'update'
            update_page = self.stack.get_child_by_name('update')
            if update_page is not None:
                update_page.show_all()
            self.stack.set_visible_child_name('update')
            self._update_nav_buttons()
        else:
            self.update_banner_lbl.set_text(tr(lang, 'update_banner_text', version=f'v{ver}'))
            self.update_banner_btn.set_label(tr(lang, 'update_banner_btn'))
            self.update_banner_box.show()
            self.update_banner_box.show_all()
            if self._active_page == 'update':
                self._switch_page('overview')

    def _start_update(self) -> None:
        if self._updating or self._pending_update is None:
            return
        lang = self._lang()
        info = self._pending_update
        ver = info.version.lstrip('vV')

        if info.download_url.startswith('simulate://'):
            self.update_err_lbl.get_style_context().remove_class('xattendo-update-error')
            self.update_err_lbl.get_style_context().add_class('xattendo-stat-green')
            self.update_err_lbl.set_text(tr(lang, 'update_simulated_ok', version=f'v{ver}'))
            self.update_err_lbl.show()
            return

        if self.update_service is None:
            return

        self._updating = True
        self.force_update_btn.set_sensitive(False)
        self.update_banner_btn.set_sensitive(False)
        self.update_err_lbl.get_style_context().remove_class('xattendo-stat-green')
        self.update_err_lbl.get_style_context().add_class('xattendo-update-error')
        self.update_err_lbl.set_text(tr(lang, 'downloading_update'))
        self.update_err_lbl.show()

        self.update_service.download_and_apply_async(
            info.download_url,
            lambda ok, msg: GLib.idle_add(self._on_update_applied, ok, msg),
        )

    def _on_update_applied(self, ok: bool, msg: str) -> bool:
        lang = self._lang()
        self._updating = False
        if ok:
            self.update_err_lbl.get_style_context().remove_class('xattendo-update-error')
            self.update_err_lbl.get_style_context().add_class('xattendo-stat-green')
            self.update_err_lbl.set_text(tr(lang, 'updated_restarting'))
            self.update_err_lbl.show()
            GLib.timeout_add(400, self._trigger_restart)
        else:
            ver = self._pending_update.version.lstrip('vV') if self._pending_update else ''
            self.force_update_btn.set_label(tr(lang, 'update_retry_btn', version=f'v{ver}'))
            self.force_update_btn.set_sensitive(True)
            self.update_banner_btn.set_sensitive(True)
            self.update_err_lbl.set_text(tr(lang, 'update_failed', msg=msg))
            self.update_err_lbl.show()
        return False

    def _trigger_restart(self) -> bool:
        if self.on_restart_after_update:
            self.on_restart_after_update()
        elif self.update_service:
            self.update_service.restart_installed()
        return False

    def _update_nav_buttons(self) -> None:
        for btn, name in (
            (self.nav_overview_btn, 'overview'),
            (self.nav_settings_btn, 'settings'),
        ):
            ctx = btn.get_style_context()
            if self._active_page == name:
                ctx.add_class('active')
            else:
                ctx.remove_class('active')

    def apply_language(self, lang: str) -> None:
        apply_popup_language(self, lang)

    def _open_link(self, target: str, fallback_url: str) -> None:
        self.hide()
        if self.on_open_web_login is not None:
            self.on_open_web_login(target)
        else:
            self.on_open_url(fallback_url)

    def contains_screen_point(self, lx: int, ly: int) -> bool:
        if not self.get_visible():
            return False
        gdk_win = self.get_window()
        if gdk_win is not None:
            rect = gdk_win.get_frame_extents()
            return (rect.x <= lx <= rect.x + rect.width) and (rect.y <= ly <= rect.y + rect.height)
        px, py = self.get_position()
        pw, ph = self.get_size()
        return (px <= lx <= px + pw) and (py <= ly <= py + ph)

    def _on_pin_clicked(self, _btn: Gtk.Button) -> None:
        self.config_service.config.position_locked = not self.config_service.config.position_locked
        self.config_service.save(notify=True)
        self._update_pin_button()

    def _update_pin_button(self) -> None:
        pinned = self.config_service.config.position_locked
        lang = self._lang()
        self.pin_icon_btn.set_tooltip_text(tr(lang, 'unpin_btn' if pinned else 'pin_btn'))
        self.pin_icon.set_active(pinned)
        ctx = self.pin_icon_btn.get_style_context()
        if pinned:
            ctx.add_class('pinned')
        else:
            ctx.remove_class('pinned')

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
            self.hide()
            return True
        return False

    def _on_settings_clicked(self, _btn: Gtk.Button) -> None:
        if self.is_force_update_active:
            return
        if self.settings_panel is not None:
            self._switch_page('settings')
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

    def position_near(self, anchor_window: Gtk.Window) -> None:
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geo = monitor.get_geometry()
        wa = monitor.get_workarea()
        panel_bottom = wa.y if wa.y > geo.y else geo.y + 28

        if hasattr(anchor_window, 'get_screen_rect'):
            px, py, pw, ph = anchor_window.get_screen_rect()
        else:
            px, py = anchor_window.get_position()
            pw, ph = anchor_window.get_size()
        _min_req, nat_req = self.get_preferred_size()
        cur_w, cur_h = self.get_size()
        mw = max(cur_w, nat_req.width) if self._active_page == 'settings' else min(cur_w, max(360, nat_req.width))
        mh = max(cur_h, nat_req.height)

        centered_x = px + (pw - mw) // 2
        target_x = max(geo.x + 8, min(centered_x, geo.x + geo.width - mw - 8))
        target_y = max(panel_bottom + 6, py + ph + 8)
        if target_y + mh > geo.y + geo.height - 8:
            target_y = max(panel_bottom + 6, py - mh - 8)
        self.move(target_x, target_y)

    def _reposition_near_anchor(self) -> bool:
        if self.get_visible() and self._anchor_window is not None:
            self.position_near(self._anchor_window)
        return False

    def open_near(
        self,
        anchor_window: Gtk.Window,
        local: Optional[LocalTrackerSnapshot],
        linked: Optional[LinkedAccountsState],
        page: str = 'overview',
    ) -> None:
        self._anchor_window = anchor_window
        self._last_local = local
        self._last_linked = linked
        self._reset_hover_states()
        self.update_content(local, linked)
        self._opened_at = time.monotonic()

        target_page = 'update' if self.is_force_update_active else page
        self._switch_page(target_page)
        self.show_all()
        if target_page == 'settings' and self.settings_panel is not None:
            self.main_header_wrap.hide()
            self.settings_panel._refresh_goals_ui()
            self.settings_panel._refresh_idle_flash_ui(self.settings_panel.idle_flash_switch.get_active())
            self.settings_panel._refresh_sound_status_ui(self.settings_panel.sound_switch.get_active())
        else:
            self.main_header_wrap.show()
            self.update_content(local, linked)
        self.resize(1, 1)
        self.position_near(anchor_window)
        self.present()
        if target_page == 'overview':
            self._start_peek_animation()
            GLib.idle_add(self._update_hover_from_pointer)

    def toggle_near(
        self,
        anchor_window: Gtk.Window,
        local: Optional[LocalTrackerSnapshot],
        linked: Optional[LinkedAccountsState],
    ) -> None:
        if self.get_visible():
            self.hide()
            return
        self.open_near(anchor_window, local, linked, page='overview')
