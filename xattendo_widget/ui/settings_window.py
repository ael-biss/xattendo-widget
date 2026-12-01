"""Dedicated Settings window with simplified Accounts card and collapsible Advanced sections."""

import time
from typing import Callable, Dict, Optional, Tuple

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk, Pango

from xattendo_widget import __version__
from xattendo_widget.constants import (
    ATTENDO_LOGIN_URL,
    AUTHOR_AVATAR_PATH,
    AUTHOR_GITHUB_HANDLE,
    AUTHOR_NAME,
    DEFAULT_ALMOST_GOAL_MINUTES,
    DEFAULT_REFRESH_INTERVAL,
    GITHUB_REPO_SLUG,
    GITHUB_REPO_URL,
)
from xattendo_widget.i18n import is_rtl, normalize_lang, tr
from xattendo_widget.models import LinkedAccountsState, VALID_BROWSERS, VALID_PILL_MODES
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.update_service import UpdateService
from xattendo_widget.ui.ring_widget import CircularAvatar, HeaderIcon
from xattendo_widget.ui.styles import apply_rtl_layout, load_state_icon

SYNC_INTERVAL_OPTIONS = (30, 60, 120, 300, 600)


class SettingsWindow(Gtk.Window):
    def __init__(
        self,
        config_service: ConfigService,
        update_service: UpdateService,
        on_reset_position: Callable[[], None],
        on_sync_accounts: Callable[[], None],
        on_open_url: Callable[[str], None],
        on_top_bar_mode_changed: Optional[Callable[[bool], None]] = None,
        on_top_bar_preset: Optional[Callable[[str], None]] = None,
        on_reload_app: Optional[Callable[[], None]] = None,
        on_quit_app: Optional[Callable[[], None]] = None,
        on_open_web_login: Optional[Callable[[str], None]] = None,
        is_child_modal_open: Optional[Callable[[], bool]] = None,
        on_open_guide: Optional[Callable[[], None]] = None,
        on_clear_cookies_and_sync: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config_service = config_service
        self.update_service = update_service
        self.on_reset_position = on_reset_position
        self.on_sync_accounts = on_sync_accounts
        self.on_open_url = on_open_url
        self.on_top_bar_mode_changed = on_top_bar_mode_changed
        self.on_top_bar_preset = on_top_bar_preset
        self.on_reload_app = on_reload_app
        self.on_quit_app = on_quit_app
        self.on_open_web_login = on_open_web_login
        self._is_child_modal_open = is_child_modal_open
        self.on_open_guide = on_open_guide
        self.on_clear_cookies_and_sync = on_clear_cookies_and_sync

        self._lang_buttons: Dict[str, Gtk.Button] = {}
        self._preset_buttons: Dict[str, Gtk.Button] = {}
        self._mode_buttons: Dict[str, Gtk.Button] = {}
        self._browser_buttons: Dict[str, Gtk.Button] = {}
        self._period_day_buttons: Dict[Optional[int], Gtk.Button] = {}
        self._draft_mode: str = 'hms'
        self._draft_browser: str = 'auto'
        self._draft_period_start_weekday: Optional[int] = None
        self._linked_state: Optional[LinkedAccountsState] = None
        self._pending_update_url: str = ''
        self._pending_update_ver: str = ''
        self._opened_at: float = 0.0

        self.set_default_size(460, 620)
        self.set_resizable(True)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class('xattendo-window')

        self.connect('delete-event', self._on_delete)
        self.connect('key-press-event', self._on_key_press)
        self.connect('focus-out-event', self._on_focus_out)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(outer)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        outer.pack_start(scrolled, True, True, 0)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_border_width(16)
        scrolled.add(root)

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        pixbuf = load_state_icon(24, 'normal')
        if pixbuf:
            header.pack_start(Gtk.Image.new_from_pixbuf(pixbuf), False, False, 0)
        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.header_title_lbl = Gtk.Label(xalign=0)
        self.header_title_lbl.get_style_context().add_class('xattendo-title')
        self.header_sub_lbl = Gtk.Label(xalign=0)
        self.header_sub_lbl.get_style_context().add_class('xattendo-subtitle')
        title_col.pack_start(self.header_title_lbl, False, False, 0)
        title_col.pack_start(self.header_sub_lbl, False, False, 0)
        header.pack_start(title_col, True, True, 0)
        root.pack_start(header, False, False, 0)

        root.pack_start(self._build_accounts_section(), False, False, 0)
        root.pack_start(self._build_language_section(), False, False, 0)
        root.pack_start(self._build_display_section(), False, False, 0)
        root.pack_start(self._build_notifications_section(), False, False, 0)
        root.pack_start(self._build_tools_section(), False, False, 0)
        root.pack_start(self._build_author_section(), False, False, 0)

        # Sticky Footer: Cancel / Save
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.set_border_width(14)

        self.cancel_btn = Gtk.Button()
        self.cancel_btn.get_style_context().add_class('xattendo-btn')
        self.cancel_btn.connect('clicked', lambda *_: self.close_window())

        self.save_btn = Gtk.Button()
        self.save_btn.get_style_context().add_class('xattendo-btn-primary')
        self.save_btn.connect('clicked', self._on_save_clicked)

        footer.pack_end(self.save_btn, False, False, 0)
        footer.pack_end(self.cancel_btn, False, False, 0)
        outer.pack_end(footer, False, False, 0)

        self._sync_from_config()

    def _lang(self) -> str:
        return normalize_lang(self.config_service.config.language)

    @staticmethod
    def _make_divider() -> Gtk.Box:
        div = Gtk.Box()
        div.get_style_context().add_class('xattendo-hero-divider')
        return div

    def _build_collapsible(self, content: Gtk.Widget) -> Tuple[Gtk.Box, Gtk.Button, Gtk.Revealer]:
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        btn = Gtk.Button()
        btn.get_style_context().add_class('xattendo-expander-btn')
        lbl = Gtk.Label(xalign=0)
        btn.add(lbl)
        btn.set_alignment(0.0, 0.5)

        revealer = Gtk.Revealer()
        revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        revealer.set_transition_duration(160)
        revealer.set_reveal_child(False)
        revealer.add(content)

        def _toggle(_b: Gtk.Button) -> None:
            revealer.set_reveal_child(not revealer.get_reveal_child())
            self._set_expander_label(btn, revealer, tr(self._lang(), 'advanced_toggle'))

        btn.connect('clicked', _toggle)
        wrap.pack_start(btn, False, False, 0)
        wrap.pack_start(revealer, False, False, 0)
        return (wrap, btn, revealer)

    @staticmethod
    def _set_expander_label(btn: Gtk.Button, revealer: Gtk.Revealer, text: str) -> None:
        arrow = '▾' if revealer.get_reveal_child() else '▸'
        child = btn.get_child()
        if isinstance(child, Gtk.Label):
            child.set_text(f'{arrow}  {text}')
        else:
            btn.set_label(f'{arrow}  {text}')

    def _build_language_section(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class('xattendo-section')

        self.lang_sec_title = Gtk.Label(xalign=0)
        self.lang_sec_title.get_style_context().add_class('xattendo-section-title')
        box.pack_start(self.lang_sec_title, False, False, 0)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.lang_field_lbl = Gtk.Label(xalign=0)
        self.lang_field_lbl.get_style_context().add_class('xattendo-field-label')
        row.pack_start(self.lang_field_lbl, True, True, 0)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btn_box.set_homogeneous(True)
        for code, title in (('en', 'English'), ('fr', 'Français'), ('ar', 'العربية')):
            btn = Gtk.Button(label=title)
            btn.connect('clicked', lambda _b, c=code: self._on_language_selected(c))
            btn_box.pack_start(btn, True, True, 0)
            self._lang_buttons[code] = btn
        row.pack_end(btn_box, False, False, 0)
        box.pack_start(row, False, False, 0)
        return box

    def _on_language_selected(self, lang: str) -> None:
        norm = normalize_lang(lang)
        if self.config_service.config.language == norm:
            return
        self.config_service.config.language = norm
        self.config_service.save(notify=True)
        self.apply_language(norm)

    def _update_language_buttons(self, lang: str) -> None:
        norm = normalize_lang(lang)
        for code, btn in self._lang_buttons.items():
            ctx = btn.get_style_context()
            ctx.remove_class('xattendo-btn')
            ctx.remove_class('xattendo-btn-primary')
            ctx.add_class('xattendo-btn-primary' if code == norm else 'xattendo-btn')

    def _build_display_section(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class('xattendo-section')

        self.topbar_sec_title = Gtk.Label(xalign=0)
        self.topbar_sec_title.get_style_context().add_class('xattendo-section-title')
        box.pack_start(self.topbar_sec_title, False, False, 0)

        mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.topbar_mode_lbl = Gtk.Label(xalign=0)
        self.topbar_mode_lbl.get_style_context().add_class('xattendo-field-label')
        self.top_bar_switch = Gtk.Switch()
        self.top_bar_switch.connect('notify::active', lambda sw, *_: self.preset_row.set_sensitive(sw.get_active()))
        mode_row.pack_start(self.topbar_mode_lbl, True, True, 0)
        mode_row.pack_end(self.top_bar_switch, False, False, 0)
        box.pack_start(mode_row, False, False, 0)

        pin_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.pin_pos_lbl = Gtk.Label(xalign=0)
        self.pin_pos_lbl.get_style_context().add_class('xattendo-field-label')
        self.pin_switch = Gtk.Switch()
        pin_row.pack_start(self.pin_pos_lbl, True, True, 0)
        pin_row.pack_end(self.pin_switch, False, False, 0)
        box.pack_start(pin_row, False, False, 0)

        eta_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.show_pill_eta_lbl = Gtk.Label(xalign=0)
        self.show_pill_eta_lbl.get_style_context().add_class('xattendo-field-label')
        self.show_pill_eta_switch = Gtk.Switch()
        eta_row.pack_start(self.show_pill_eta_lbl, True, True, 0)
        eta_row.pack_end(self.show_pill_eta_switch, False, False, 0)
        box.pack_start(eta_row, False, False, 0)

        adv_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.topbar_hint_lbl = Gtk.Label(xalign=0)
        self.topbar_hint_lbl.set_line_wrap(True)
        self.topbar_hint_lbl.set_max_width_chars(44)
        self.topbar_hint_lbl.get_style_context().add_class('xattendo-hint')
        adv_body.pack_start(self.topbar_hint_lbl, False, False, 0)

        self.preset_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.preset_row.set_homogeneous(True)
        for preset in ('left', 'center_right', 'right'):
            btn = Gtk.Button()
            btn.get_style_context().add_class('xattendo-btn')
            btn.connect('clicked', lambda _b, p=preset: self._on_preset_clicked(p))
            self.preset_row.pack_start(btn, True, True, 0)
            self._preset_buttons[preset] = btn
        adv_body.pack_start(self.preset_row, False, False, 0)

        self.pill_mode_lbl = Gtk.Label(xalign=0)
        self.pill_mode_lbl.get_style_context().add_class('xattendo-hint')
        adv_body.pack_start(self.pill_mode_lbl, False, False, 2)

        self.pill_mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.pill_mode_row.set_homogeneous(True)
        for mode in VALID_PILL_MODES:
            btn = Gtk.Button()
            btn.connect('clicked', lambda _b, m=mode: self._select_pill_mode(m))
            self.pill_mode_row.pack_start(btn, True, True, 0)
            self._mode_buttons[mode] = btn
        adv_body.pack_start(self.pill_mode_row, False, False, 0)

        box.pack_start(self._make_divider(), False, False, 0)
        disp_adv_wrap, self.disp_adv_btn, self.disp_adv_revealer = self._build_collapsible(adv_body)
        box.pack_start(disp_adv_wrap, False, False, 0)

        return box

    def _select_pill_mode(self, mode: str) -> None:
        self._draft_mode = mode
        for m, btn in self._mode_buttons.items():
            ctx = btn.get_style_context()
            ctx.remove_class('xattendo-btn')
            ctx.remove_class('xattendo-btn-primary')
            ctx.add_class('xattendo-btn-primary' if m == mode else 'xattendo-btn')

    def _on_preset_clicked(self, preset: str) -> None:
        if self.on_top_bar_preset:
            self.on_top_bar_preset(preset)

    def _build_accounts_section(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class('xattendo-section')

        # Header: Accounts  ---  Synced X min ago
        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.acc_sec_title = Gtk.Label(xalign=0)
        self.acc_sec_title.get_style_context().add_class('xattendo-field-label')
        self.acc_synced_lbl = Gtk.Label(xalign=1)
        self.acc_synced_lbl.get_style_context().add_class('xattendo-hint')
        hdr_row.pack_start(self.acc_sec_title, True, True, 0)
        hdr_row.pack_end(self.acc_synced_lbl, False, False, 0)
        box.pack_start(hdr_row, False, False, 0)

        # Account rows: ● 42 Intra / ● Attendo
        intra_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        intra_row.get_style_context().add_class('xattendo-account-row')
        self.intra_dot_lbl = Gtk.Label(label='●')
        self.intra_dot_lbl.get_style_context().add_class('xattendo-account-dot')
        intra_name_lbl = Gtk.Label(label='42 Intra', xalign=0)
        intra_name_lbl.get_style_context().add_class('xattendo-field-label')
        self.intra_status_lbl = Gtk.Label(xalign=1)
        self.intra_status_lbl.get_style_context().add_class('xattendo-account-state')
        intra_row.pack_start(self.intra_dot_lbl, False, False, 0)
        intra_row.pack_start(intra_name_lbl, True, True, 0)
        intra_row.pack_end(self.intra_status_lbl, False, False, 0)
        box.pack_start(intra_row, False, False, 0)

        box.pack_start(self._make_divider(), False, False, 0)

        att_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        att_row.get_style_context().add_class('xattendo-account-row')
        self.attendo_dot_lbl = Gtk.Label(label='●')
        self.attendo_dot_lbl.get_style_context().add_class('xattendo-account-dot')
        att_name_lbl = Gtk.Label(label='Attendo', xalign=0)
        att_name_lbl.get_style_context().add_class('xattendo-field-label')
        self.attendo_status_lbl = Gtk.Label(xalign=1)
        self.attendo_status_lbl.get_style_context().add_class('xattendo-account-state')
        att_row.pack_start(self.attendo_dot_lbl, False, False, 0)
        att_row.pack_start(att_name_lbl, True, True, 0)
        att_row.pack_end(self.attendo_status_lbl, False, False, 0)
        box.pack_start(att_row, False, False, 0)

        # Primary Sync now + Sign in buttons
        self.sync_now_btn = Gtk.Button()
        self.sync_now_btn.get_style_context().add_class('xattendo-btn-sync')
        self.sync_now_btn.connect('clicked', lambda *_: self.on_sync_accounts())
        box.pack_start(self.sync_now_btn, False, False, 2)

        self.web_login_btn = Gtk.Button()
        self.web_login_btn.get_style_context().add_class('xattendo-btn')
        self.web_login_btn.connect('clicked', self._on_web_login_clicked)
        box.pack_start(self.web_login_btn, False, False, 0)

        box.pack_start(self._make_divider(), False, False, 0)

        # Auto-sync every [dropdown]
        int_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.refresh_int_lbl = Gtk.Label(xalign=0)
        self.refresh_int_lbl.get_style_context().add_class('xattendo-field-label')
        self.refresh_combo = Gtk.ComboBoxText()
        int_row.pack_start(self.refresh_int_lbl, True, True, 0)
        int_row.pack_end(self.refresh_combo, False, False, 0)
        box.pack_start(int_row, False, False, 0)

        box.pack_start(self._make_divider(), False, False, 0)

        # Collapsible Advanced section
        adv_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        self.browser_lbl = Gtk.Label(xalign=0)
        self.browser_lbl.get_style_context().add_class('xattendo-hint')
        adv_body.pack_start(self.browser_lbl, False, False, 0)

        self.browser_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.browser_row.set_homogeneous(True)
        for b in VALID_BROWSERS:
            btn = Gtk.Button()
            btn.connect('clicked', lambda _b, br=b: self._select_browser(br))
            self.browser_row.pack_start(btn, True, True, 0)
            self._browser_buttons[b] = btn
        adv_body.pack_start(self.browser_row, False, False, 0)

        self.period_start_day_lbl = Gtk.Label(xalign=0)
        self.period_start_day_lbl.get_style_context().add_class('xattendo-hint')
        adv_body.pack_start(self.period_start_day_lbl, False, False, 0)

        self.period_day_row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.period_day_row1.set_homogeneous(True)
        for wd in (None, 0, 1, 2):
            btn = Gtk.Button()
            btn.connect('clicked', lambda _b, w=wd: self._select_period_start_day(w))
            self.period_day_row1.pack_start(btn, True, True, 0)
            self._period_day_buttons[wd] = btn
        adv_body.pack_start(self.period_day_row1, False, False, 0)

        self.period_day_row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.period_day_row2.set_homogeneous(True)
        for wd in (3, 4, 5, 6):
            btn = Gtk.Button()
            btn.connect('clicked', lambda _b, w=wd: self._select_period_start_day(w))
            self.period_day_row2.pack_start(btn, True, True, 0)
            self._period_day_buttons[wd] = btn
        adv_body.pack_start(self.period_day_row2, False, False, 0)

        adv_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        adv_actions.set_homogeneous(True)
        self.relink_btn = Gtk.Button()
        self.relink_btn.get_style_context().add_class('xattendo-btn')
        self.relink_btn.connect('clicked', self._on_web_login_clicked)

        self.clear_cookies_btn = Gtk.Button()
        self.clear_cookies_btn.get_style_context().add_class('xattendo-btn')
        self.clear_cookies_btn.get_style_context().add_class('xattendo-btn-danger')
        self.clear_cookies_btn.get_style_context().add_class('xattendo-btn-danger-text')
        self.clear_cookies_btn.connect('clicked', self._on_clear_cookies_clicked)

        adv_actions.pack_start(self.relink_btn, True, True, 0)
        adv_actions.pack_start(self.clear_cookies_btn, True, True, 0)
        adv_body.pack_start(adv_actions, False, False, 2)

        acc_adv_wrap, self.acc_adv_btn, self.acc_adv_revealer = self._build_collapsible(adv_body)
        box.pack_start(acc_adv_wrap, False, False, 0)

        return box

    def _select_browser(self, browser: str) -> None:
        self._draft_browser = browser
        for b, btn in self._browser_buttons.items():
            ctx = btn.get_style_context()
            ctx.remove_class('xattendo-btn')
            ctx.remove_class('xattendo-btn-primary')
            ctx.add_class('xattendo-btn-primary' if b == browser else 'xattendo-btn')

    def _select_period_start_day(self, weekday: Optional[int]) -> None:
        self._draft_period_start_weekday = weekday
        for wd, btn in self._period_day_buttons.items():
            ctx = btn.get_style_context()
            ctx.remove_class('xattendo-btn')
            ctx.remove_class('xattendo-btn-primary')
            ctx.add_class('xattendo-btn-primary' if wd == weekday else 'xattendo-btn')

    def _build_notifications_section(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.get_style_context().add_class('xattendo-section')

        self.notif_sec_title = Gtk.Label(xalign=0)
        self.notif_sec_title.get_style_context().add_class('xattendo-section-title')
        box.pack_start(self.notif_sec_title, False, False, 0)

        notif_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.notif_lbl = Gtk.Label(xalign=0)
        self.notif_lbl.get_style_context().add_class('xattendo-field-label')
        self.notif_switch = Gtk.Switch()
        notif_row.pack_start(self.notif_lbl, True, True, 0)
        notif_row.pack_end(self.notif_switch, False, False, 0)
        box.pack_start(notif_row, False, False, 0)

        adv_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        goal_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.goal_notify_lbl = Gtk.Label(xalign=0)
        self.goal_notify_lbl.get_style_context().add_class('xattendo-field-label')
        self.goal_notify_switch = Gtk.Switch()
        goal_row.pack_start(self.goal_notify_lbl, True, True, 0)
        goal_row.pack_end(self.goal_notify_switch, False, False, 0)
        adv_body.pack_start(goal_row, False, False, 0)

        almost_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.almost_lbl = Gtk.Label(xalign=0)
        self.almost_lbl.get_style_context().add_class('xattendo-field-label')
        self.almost_switch = Gtk.Switch()
        self.almost_switch.connect('notify::active', lambda sw, *_: self.almost_spin.set_sensitive(sw.get_active()))
        almost_row.pack_start(self.almost_lbl, True, True, 0)
        almost_row.pack_end(self.almost_switch, False, False, 0)
        adv_body.pack_start(almost_row, False, False, 0)

        min_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.almost_min_lbl = Gtk.Label(xalign=0)
        self.almost_min_lbl.get_style_context().add_class('xattendo-hint')
        adj = Gtk.Adjustment(value=DEFAULT_ALMOST_GOAL_MINUTES, lower=5, upper=120, step_increment=5, page_increment=15)
        self.almost_spin = Gtk.SpinButton(adjustment=adj, numeric=True)
        self.almost_spin.set_width_chars(3)
        self.min_unit_lbl = Gtk.Label(xalign=0)
        self.min_unit_lbl.get_style_context().add_class('xattendo-hint')
        min_row.pack_start(self.almost_min_lbl, True, True, 0)
        min_row.pack_end(self.min_unit_lbl, False, False, 2)
        min_row.pack_end(self.almost_spin, False, False, 4)
        adv_body.pack_start(min_row, False, False, 0)

        box.pack_start(self._make_divider(), False, False, 0)
        notif_adv_wrap, self.notif_adv_btn, self.notif_adv_revealer = self._build_collapsible(adv_body)
        box.pack_start(notif_adv_wrap, False, False, 0)

        return box

    def _build_tools_section(self) -> Gtk.Widget:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_homogeneous(True)
        self.guide_btn = Gtk.Button()
        self.guide_btn.get_style_context().add_class('xattendo-btn')
        self.guide_btn.connect('clicked', self._on_guide_clicked)

        self.reset_pos_btn = Gtk.Button()
        self.reset_pos_btn.get_style_context().add_class('xattendo-btn')
        self.reset_pos_btn.connect('clicked', lambda *_: self.on_reset_position())
        row.pack_start(self.guide_btn, True, True, 0)
        row.pack_start(self.reset_pos_btn, True, True, 0)
        outer.pack_start(row, False, False, 0)

        app_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        app_row.set_homogeneous(True)
        self.reload_app_btn = Gtk.Button()
        self.reload_app_btn.get_style_context().add_class('xattendo-btn')
        self.reload_app_btn.connect('clicked', self._on_reload_clicked)

        self.quit_app_btn = Gtk.Button()
        self.quit_app_btn.get_style_context().add_class('xattendo-btn')
        self.quit_app_btn.get_style_context().add_class('xattendo-btn-danger')
        self.quit_app_btn.connect('clicked', self._on_quit_clicked)

        app_row.pack_start(self.reload_app_btn, True, True, 0)
        app_row.pack_start(self.quit_app_btn, True, True, 0)
        outer.pack_start(app_row, False, False, 0)

        upd_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        upd_box.get_style_context().add_class('xattendo-section')
        self.update_status_lbl = Gtk.Label(xalign=0)
        self.update_status_lbl.get_style_context().add_class('xattendo-hint')
        self.update_btn = Gtk.Button()
        self.update_btn.get_style_context().add_class('xattendo-btn')
        self.update_btn.connect('clicked', self._on_update_clicked)
        upd_box.pack_start(self.update_status_lbl, True, True, 0)
        upd_box.pack_end(self.update_btn, False, False, 0)
        outer.pack_start(upd_box, False, False, 0)

        return outer

    def _build_author_section(self) -> Gtk.Widget:
        self.author_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=11)
        self.author_card.get_style_context().add_class('xattendo-author-card')

        self.author_avatar = CircularAvatar(AUTHOR_AVATAR_PATH, size=40, fallback_initials='AE')
        self.author_card.pack_start(self.author_avatar, False, False, 0)

        info_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        info_col.set_valign(Gtk.Align.CENTER)

        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        self.author_name_lbl = Gtk.Label(label=AUTHOR_NAME, xalign=0)
        self.author_name_lbl.get_style_context().add_class('xattendo-author-name')
        self.author_role_badge = Gtk.Label()
        self.author_role_badge.set_valign(Gtk.Align.CENTER)
        self.author_role_badge.get_style_context().add_class('xattendo-author-badge')
        top_row.pack_start(self.author_name_lbl, False, False, 0)
        top_row.pack_start(self.author_role_badge, False, False, 0)
        info_col.pack_start(top_row, False, False, 0)

        self.author_sub_lbl = Gtk.Label(label=f'@{AUTHOR_GITHUB_HANDLE} · {GITHUB_REPO_SLUG}', xalign=0)
        self.author_sub_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.author_sub_lbl.get_style_context().add_class('xattendo-author-sub')
        info_col.pack_start(self.author_sub_lbl, False, False, 0)

        self.author_card.pack_start(info_col, True, True, 0)

        self.author_github_btn = Gtk.Button()
        self.author_github_btn.set_valign(Gtk.Align.CENTER)
        self.author_github_btn.set_tooltip_text(GITHUB_REPO_URL)
        self.author_github_btn.get_style_context().add_class('xattendo-github-btn')
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btn_box.pack_start(HeaderIcon('external_link', size=13), False, False, 0)
        self.author_github_lbl = Gtk.Label()
        btn_box.pack_start(self.author_github_lbl, False, False, 0)
        self.author_github_btn.add(btn_box)
        self.author_github_btn.connect('clicked', lambda *_: self.on_open_url(GITHUB_REPO_URL))
        self.author_card.pack_end(self.author_github_btn, False, False, 0)

        return self.author_card

    def _on_reload_clicked(self, _btn: Gtk.Button) -> None:
        self.hide()
        if self.on_reload_app:
            self.on_reload_app()

    def _on_quit_clicked(self, _btn: Gtk.Button) -> None:
        self.hide()
        if self.on_quit_app:
            self.on_quit_app()
        else:
            Gtk.main_quit()

    def update_linked_status(self, linked: Optional[LinkedAccountsState]) -> None:
        self._linked_state = linked
        lang = self._lang()
        intra_ok = bool(linked and linked.intra_linked)
        att_ok = bool(linked and linked.attendo_linked)

        for widgets, ok in (
            ((self.intra_dot_lbl, self.intra_status_lbl), intra_ok),
            ((self.attendo_dot_lbl, self.attendo_status_lbl), att_ok),
        ):
            for w in widgets:
                ctx = w.get_style_context()
                if ok:
                    ctx.add_class('linked')
                else:
                    ctx.remove_class('linked')

        self.intra_status_lbl.set_text(tr(lang, 'linked_badge' if intra_ok else 'not_linked_badge'))
        self.attendo_status_lbl.set_text(tr(lang, 'linked_badge' if att_ok else 'not_linked_badge'))

        if linked is None or not linked.fetched_at:
            self.acc_synced_lbl.set_text(tr(lang, 'not_synced_yet'))
            return
        age = max(0, int(time.time() - linked.fetched_at))
        if age < 60:
            self.acc_synced_lbl.set_text(tr(lang, 'synced_just_now'))
        elif age < 3600:
            self.acc_synced_lbl.set_text(tr(lang, 'synced_min_ago', mins=age // 60))
        else:
            self.acc_synced_lbl.set_text(tr(lang, 'synced_hr_ago', hours=age // 3600))

    def _repopulate_refresh_combo(self, lang: str, selected_id: Optional[str] = None) -> None:
        prev_id = selected_id or self.refresh_combo.get_active_id() or str(DEFAULT_REFRESH_INTERVAL)
        self.refresh_combo.remove_all()
        for sec in SYNC_INTERVAL_OPTIONS:
            self.refresh_combo.append(str(sec), tr(lang, f'sync_opt_{sec}'))
        if not self.refresh_combo.set_active_id(prev_id):
            self.refresh_combo.set_active_id(str(DEFAULT_REFRESH_INTERVAL))

    def apply_language(self, lang: str) -> None:
        norm = normalize_lang(lang)
        ltr_keep = [
            self.refresh_combo,
            self.preset_row,
            self.pill_mode_row,
            self.browser_row,
            self.period_day_row1,
            self.period_day_row2,
            self.almost_spin,
            self.author_sub_lbl,
            self.author_github_btn,
        ]
        apply_rtl_layout(self, is_rtl(norm), ltr_widgets=ltr_keep)

        self.set_title(tr(norm, 'settings_win_title'))
        self.header_title_lbl.set_text(tr(norm, 'widget_settings'))
        self.header_sub_lbl.set_text(tr(norm, 'settings_subtitle'))

        self.acc_sec_title.set_text(tr(norm, 'accounts_title'))
        self.sync_now_btn.set_label(f"↻  {tr(norm, 'sync_now_btn')}")
        self.web_login_btn.set_label(tr(norm, 'web_login_btn'))
        self.refresh_int_lbl.set_text(tr(norm, 'auto_sync_every'))
        self._repopulate_refresh_combo(norm)
        self.browser_lbl.set_text(tr(norm, 'browser_pref_label'))
        for b in VALID_BROWSERS:
            self._browser_buttons[b].set_label(tr(norm, f'browser_{b}'))
        self.period_start_day_lbl.set_text(tr(norm, 'period_start_day_label'))
        self._period_day_buttons[None].set_label(tr(norm, 'period_start_auto'))
        for wd in range(7):
            self._period_day_buttons[wd].set_label(tr(norm, f'wd_short_{wd}'))
        self.relink_btn.set_label(tr(norm, 'relink_accounts_btn'))
        self.clear_cookies_btn.set_label(tr(norm, 'clear_cookies_btn'))
        self.update_linked_status(self._linked_state)

        self.lang_sec_title.set_text(tr(norm, 'sec_language'))
        self.lang_field_lbl.set_text(tr(norm, 'language_label'))
        self._update_language_buttons(norm)

        self.topbar_sec_title.set_text(tr(norm, 'sec_top_bar'))
        self.topbar_mode_lbl.set_text(tr(norm, 'dock_top_bar'))
        self.pin_pos_lbl.set_text(tr(norm, 'pin_position_toggle'))
        self.show_pill_eta_lbl.set_text(tr(norm, 'show_pill_eta_toggle'))
        self.topbar_hint_lbl.set_text(tr(norm, 'top_bar_hint'))
        self._preset_buttons['left'].set_label(tr(norm, 'preset_left'))
        self._preset_buttons['center_right'].set_label(tr(norm, 'preset_center_right'))
        self._preset_buttons['right'].set_label(tr(norm, 'preset_right'))

        self.pill_mode_lbl.set_text(tr(norm, 'pill_display_mode_label'))
        self._mode_buttons['hms'].set_label(tr(norm, 'mode_hms'))
        self._mode_buttons['hours'].set_label(tr(norm, 'mode_hours'))
        self._mode_buttons['period_pct'].set_label(tr(norm, 'mode_period_pct'))

        self.notif_sec_title.set_text(tr(norm, 'sec_notifications'))
        self.notif_lbl.set_text(tr(norm, 'desktop_notifications'))
        self.goal_notify_lbl.set_text(tr(norm, 'goal_reached_notify'))
        self.almost_lbl.set_text(tr(norm, 'almost_goal_toggle'))
        self.almost_min_lbl.set_text(tr(norm, 'minutes_before_goal'))
        self.min_unit_lbl.set_text(tr(norm, 'min_short'))

        adv_text = tr(norm, 'advanced_toggle')
        self._set_expander_label(self.acc_adv_btn, self.acc_adv_revealer, adv_text)
        self._set_expander_label(self.disp_adv_btn, self.disp_adv_revealer, adv_text)
        self._set_expander_label(self.notif_adv_btn, self.notif_adv_revealer, adv_text)

        self.guide_btn.set_label(tr(norm, 'open_guide_btn'))
        self.reset_pos_btn.set_label(tr(norm, 'reset_position'))
        self.reload_app_btn.set_label(tr(norm, 'reload_app'))
        self.quit_app_btn.set_label(tr(norm, 'quit_app'))

        if self._pending_update_ver:
            self.update_status_lbl.set_text(tr(norm, 'update_available_lbl', version=self._pending_update_ver))
            self.update_btn.set_label(tr(norm, 'install_version', version=self._pending_update_ver))
        else:
            self.update_status_lbl.set_text(tr(norm, 'version_label', version=__version__))
            self.update_btn.set_label(tr(norm, 'check_updates'))

        self.cancel_btn.set_label(tr(norm, 'cancel'))
        self.save_btn.set_label(tr(norm, 'save'))

        self.author_role_badge.set_text(tr(norm, 'author_role_badge'))
        self.author_github_lbl.set_text(tr(norm, 'github_repo_btn'))

    def _on_update_clicked(self, _btn: Gtk.Button) -> None:
        lang = self._lang()
        if self._pending_update_url:
            self.update_btn.set_sensitive(False)
            self.update_status_lbl.set_text(tr(lang, 'downloading_update'))
            self.update_service.download_and_apply_async(
                self._pending_update_url,
                lambda ok, msg: GLib.idle_add(self._on_update_applied, ok, msg),
            )
            return

        self.update_btn.set_sensitive(False)
        self.update_status_lbl.set_text(tr(lang, 'checking_updates'))
        self.update_service.check_async(
            lambda ver, url, err: GLib.idle_add(self._on_update_checked, ver, url, err)
        )

    def _on_update_checked(self, version, url, error) -> bool:
        lang = self._lang()
        self.update_btn.set_sensitive(True)
        if error:
            self.update_status_lbl.set_text(f'v{__version__} • {error}')
        elif version and url:
            self._pending_update_url = url
            self._pending_update_ver = version
            self.update_status_lbl.set_text(tr(lang, 'update_available_lbl', version=version))
            self.update_btn.set_label(tr(lang, 'install_version', version=version))
            self.update_btn.get_style_context().add_class('xattendo-btn-primary')
        else:
            self.update_status_lbl.set_text(tr(lang, 'up_to_date', version=__version__))
        return False

    def _on_update_applied(self, ok: bool, msg: str) -> bool:
        lang = self._lang()
        if ok:
            self.update_status_lbl.set_text(tr(lang, 'updated_restarting'))
            GLib.timeout_add(400, self.update_service.restart_installed)
        else:
            self.update_btn.set_sensitive(True)
            self.update_status_lbl.set_text(tr(lang, 'update_failed', msg=msg))
        return False

    def _sync_from_config(self) -> None:
        cfg = self.config_service.config
        self.top_bar_switch.set_active(cfg.top_bar_mode)
        self.pin_switch.set_active(cfg.position_locked)
        self.show_pill_eta_switch.set_active(cfg.show_pill_eta)
        self.preset_row.set_sensitive(cfg.top_bar_mode)
        self._select_pill_mode(cfg.pill_display_mode)
        self._select_browser(cfg.browser_preference)
        self._select_period_start_day(cfg.period_start_weekday)
        closest = min(SYNC_INTERVAL_OPTIONS, key=lambda s: abs(s - cfg.refresh_interval_seconds))
        self.apply_language(cfg.language)
        self.refresh_combo.set_active_id(str(closest))
        self.notif_switch.set_active(cfg.notifications_enabled)
        self.goal_notify_switch.set_active(cfg.goal_reached_notify)
        self.almost_switch.set_active(cfg.almost_goal_enabled)
        self.almost_spin.set_value(cfg.almost_goal_minutes)
        self.almost_spin.set_sensitive(cfg.almost_goal_enabled)

    def _on_save_clicked(self, _btn: Gtk.Button) -> None:
        cfg = self.config_service.config
        prev_top_bar_mode = cfg.top_bar_mode

        cfg.top_bar_mode = self.top_bar_switch.get_active()
        cfg.position_locked = self.pin_switch.get_active()
        cfg.show_pill_eta = self.show_pill_eta_switch.get_active()
        cfg.pill_display_mode = self._draft_mode
        cfg.browser_preference = self._draft_browser
        cfg.period_start_weekday = self._draft_period_start_weekday
        try:
            cfg.refresh_interval_seconds = int(self.refresh_combo.get_active_id() or DEFAULT_REFRESH_INTERVAL)
        except ValueError:
            cfg.refresh_interval_seconds = DEFAULT_REFRESH_INTERVAL
        cfg.notifications_enabled = self.notif_switch.get_active()
        cfg.goal_reached_notify = self.goal_notify_switch.get_active()
        cfg.almost_goal_enabled = self.almost_switch.get_active()
        cfg.almost_goal_minutes = int(self.almost_spin.get_value())

        self.hide()
        if cfg.top_bar_mode != prev_top_bar_mode and self.on_top_bar_mode_changed:
            self.config_service.save(notify=False)
            GLib.idle_add(self.on_top_bar_mode_changed, cfg.top_bar_mode)
        else:
            self.config_service.save(notify=True)
            self.on_sync_accounts()

    def _on_guide_clicked(self, _btn: Gtk.Button) -> None:
        self.hide()
        if self.on_open_guide:
            self.on_open_guide()

    def _on_web_login_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_open_web_login is not None:
            self.on_open_web_login('both')
        else:
            self.on_open_url(ATTENDO_LOGIN_URL)

    def _on_clear_cookies_clicked(self, _btn: Gtk.Button) -> None:
        self.config_service.config.browser_preference = self._draft_browser
        self.acc_synced_lbl.set_text(tr(self._lang(), 'clearing_cookies_status'))
        if self.on_clear_cookies_and_sync is not None:
            self.on_clear_cookies_and_sync()

    def sync_captured_credentials(self) -> None:
        """Kept as a no-op hook for PillWindow credential capture callbacks."""

    def set_available_update(self, version: str, url: str) -> None:
        self._pending_update_ver = version
        self._pending_update_url = url
        lang = self._lang()
        self.update_status_lbl.set_text(tr(lang, 'update_available_lbl', version=version))
        self.update_btn.set_label(tr(lang, 'install_version', version=version))
        self.update_btn.get_style_context().add_class('xattendo-btn-primary')

    @property
    def is_modal_open(self) -> bool:
        return bool(self._is_child_modal_open()) if self._is_child_modal_open else False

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

    def _on_focus_out(self, _widget, _event) -> bool:
        if not self.get_visible() or self.is_modal_open or (time.monotonic() - self._opened_at) < 0.20:
            return False
        display = Gdk.Display.get_default()
        if display is not None:
            seat = display.get_default_seat()
            pointer = seat.get_pointer() if seat is not None else None
            if pointer is not None:
                _screen, px, py = pointer.get_position()
                if self.contains_screen_point(px, py):
                    return False
        self.close_window()
        return False

    def _on_key_press(self, _widget, event) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self.close_window()
            return True
        return False

    def _on_delete(self, _widget, _event) -> bool:
        self.close_window()
        return True

    def close_window(self) -> None:
        self.hide()

    def open_window(self, linked: Optional[LinkedAccountsState] = None) -> None:
        if linked is not None:
            self._linked_state = linked
        self._opened_at = time.monotonic()
        self._sync_from_config()
        self.show_all()
        self.present_with_time(Gtk.get_current_event_time() or Gdk.CURRENT_TIME)
