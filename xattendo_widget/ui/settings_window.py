"""4-tab Widget Settings window (General | Goals | Alerts | About) with progressive disclosure."""

import datetime
import time
from typing import Callable, Dict, List, Optional, Set, Tuple

import cairo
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
    DEFAULT_IDLE_FLASH_SECONDS,
    DEFAULT_IDLE_OVERLAY_COLOR,
    DEFAULT_IDLE_OVERLAY_OPACITY,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_SOUND_PRESET,
    DEFAULT_SOUND_VOLUME,
    GITHUB_REPO_SLUG,
    GITHUB_REPO_URL,
    IDLE_OVERLAY_PRESET_COLORS,
    MAX_IDLE_FLASH_SECONDS,
    MAX_IDLE_OVERLAY_OPACITY,
    MAX_IDLE_OVERLAY_SIZE_PCT,
    MAX_MANUAL_DAILY_TARGET_MINUTES,
    MAX_SOUND_VOLUME,
    MIN_IDLE_FLASH_SECONDS,
    MIN_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_SIZE_PCT,
    MIN_MANUAL_DAILY_TARGET_MINUTES,
    MIN_SOUND_VOLUME,
    OVERLAY_POSITION_PRESETS,
    OVERLAY_SIZE_PRESETS,
    VALID_SOUND_PRESETS,
)
from xattendo_widget.core.calculator import (
    campus_today,
    can_add_off_day,
    compute_auto_daily_plan,
    format_compact_hours,
    max_weekly_off_days,
)
from xattendo_widget.i18n import is_rtl, normalize_lang, tr
from xattendo_widget.models import (
    AutoDailyPlan,
    LinkedAccountsState,
    LocalTrackerSnapshot,
    VALID_BROWSERS,
    VALID_PILL_MODES,
    normalize_hex_color,
    parse_hex_color,
)
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.update_service import UpdateService
from xattendo_widget.ui.ring_widget import CircularAvatar, HeaderIcon, OverlaySizePreview
from xattendo_widget.ui.styles import apply_rtl_layout

SYNC_INTERVAL_OPTIONS = (30, 60, 120, 300, 600)


def _format_hm_colon(minutes: int) -> str:
    hrs, mins = divmod(max(0, int(minutes)), 60)
    return f'{hrs:02d}:{mins:02d}'


def _format_tile_hm(minutes: int) -> str:
    hrs, mins = divmod(max(0, int(minutes)), 60)
    return f'{hrs}h {mins:02d}'


class DurationStepper(Gtk.Box):
    """Compact '- HH:MM +' stepper widget for daily target duration."""

    def __init__(
        self,
        initial_minutes: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
        step_minutes: int = 15,
        on_changed: Optional[Callable[[int], None]] = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.get_style_context().add_class('xattendo-stepper')
        self._step = max(1, int(step_minutes))
        self._minutes = max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(initial_minutes)))
        self._on_changed = on_changed

        self.minus_btn = Gtk.Button(label='−')
        self.minus_btn.get_style_context().add_class('xattendo-stepper-btn')
        self.minus_btn.connect('clicked', lambda *_: self._nudge(-self._step))

        self.val_lbl = Gtk.Label(label=_format_hm_colon(self._minutes))
        self.val_lbl.set_direction(Gtk.TextDirection.LTR)
        self.val_lbl.set_width_chars(5)
        self.val_lbl.get_style_context().add_class('xattendo-stepper-val')

        self.plus_btn = Gtk.Button(label='+')
        self.plus_btn.get_style_context().add_class('xattendo-stepper-btn')
        self.plus_btn.connect('clicked', lambda *_: self._nudge(self._step))

        self.pack_start(self.minus_btn, False, False, 0)
        self.pack_start(self.val_lbl, False, False, 0)
        self.pack_start(self.plus_btn, False, False, 0)

    def get_minutes(self) -> int:
        return self._minutes

    def set_minutes(self, minutes: int, notify: bool = False, allow_zero: bool = False) -> None:
        if allow_zero and int(minutes) <= 0:
            clamped = 0
        else:
            clamped = max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, int(minutes)))
        if clamped != self._minutes or self.val_lbl.get_text() != _format_hm_colon(clamped):
            self._minutes = clamped
            self.val_lbl.set_text(_format_hm_colon(clamped))
            if notify and self._on_changed:
                self._on_changed(self._minutes)

    def _nudge(self, delta: int) -> None:
        self.set_minutes(self._minutes + delta, notify=True)


class SettingsPanel(Gtk.Box):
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
        on_preview_idle_overlay: Optional[Callable[[str, float, int, float, float], None]] = None,
        on_test_sound: Optional[Callable[[int, str], None]] = None,
        on_close_panel: Optional[Callable[[], None]] = None,
        on_hide_host: Optional[Callable[[], None]] = None,
        get_parent_window: Optional[Callable[[], Optional[Gtk.Window]]] = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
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
        self.on_preview_idle_overlay = on_preview_idle_overlay
        self.on_test_sound = on_test_sound
        self.on_close_panel = on_close_panel
        self.on_hide_host = on_hide_host
        self._get_parent_window_cb = get_parent_window

        self._host_open_cb: Optional[Callable[[Optional[LinkedAccountsState], Optional[LocalTrackerSnapshot]], None]] = None
        self._host_close_cb: Optional[Callable[[], None]] = None
        self._host_visible_cb: Optional[Callable[[], bool]] = None
        self._host_contains_cb: Optional[Callable[[int, int], bool]] = None

        self._active_tab: str = 'general'
        self._tab_buttons: Dict[str, Gtk.Button] = {}
        self._lang_buttons: Dict[str, Gtk.Button] = {}
        self._preset_buttons: Dict[str, Gtk.Button] = {}
        self._mode_buttons: Dict[str, Gtk.Button] = {}
        self._browser_buttons: Dict[str, Gtk.Button] = {}
        self._period_day_buttons: Dict[Optional[int], Gtk.Button] = {}
        self._goal_day_tiles: Dict[int, Tuple[Gtk.Button, Gtk.Label, Gtk.Label, Gtk.Label]] = {}
        self._overlay_size_preset_buttons: Dict[str, Gtk.Button] = {}
        self._overlay_pos_buttons: Dict[str, Gtk.Button] = {}
        self._overlay_color_buttons: Dict[str, Gtk.Button] = {}
        self._disclosures: List[Tuple[Gtk.Button, Gtk.Label, Gtk.Revealer]] = []

        self._draft_mode: str = 'hms'
        self._draft_browser: str = 'auto'
        self._draft_period_start_weekday: Optional[int] = None
        self._draft_manual_enabled: bool = False
        self._draft_default_target_min: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES
        self._draft_day_targets: Dict[int, int] = {}
        self._draft_off_weekdays: Set[int] = set()
        self._draft_skipped_dates: List[str] = []
        self._selected_goal_wd: Optional[int] = None
        self._draft_overlay_color: str = DEFAULT_IDLE_OVERLAY_COLOR
        self._draft_overlay_pos_x: float = DEFAULT_IDLE_OVERLAY_POS_X
        self._draft_overlay_pos_y: float = DEFAULT_IDLE_OVERLAY_POS_Y
        self._draft_sound_preset: str = DEFAULT_SOUND_PRESET
        self._syncing_idle_time: bool = False
        self._syncing_day_controls: bool = False
        self._goals_transient_warning: str = ''

        self._color_dialog_open: bool = False
        self._date_dialog_open: bool = False
        self._linked_state: Optional[LinkedAccountsState] = None
        self._local_snapshot: Optional[LocalTrackerSnapshot] = None
        self._pending_update_url: str = ''
        self._pending_update_ver: str = ''

        # Top Header ([X] Widget Settings + dynamic tab subtitle)
        header_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        header_wrap.set_border_width(12)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        badge_x = Gtk.Label(label='X')
        badge_x.get_style_context().add_class('xattendo-badge-x')
        badge_x.set_valign(Gtk.Align.CENTER)
        header.pack_start(badge_x, False, False, 0)

        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.header_title_lbl = Gtk.Label(xalign=0)
        self.header_title_lbl.get_style_context().add_class('xattendo-title')
        self.header_sub_lbl = Gtk.Label(xalign=0)
        self.header_sub_lbl.get_style_context().add_class('xattendo-subtitle')
        title_col.pack_start(self.header_title_lbl, False, False, 0)
        title_col.pack_start(self.header_sub_lbl, False, False, 0)
        header.pack_start(title_col, True, True, 0)
        header_wrap.pack_start(header, False, False, 0)
        self.pack_start(header_wrap, False, False, 0)

        # 4-Tab Bar: General | Goals | Alerts | About
        tab_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        tab_bar.set_homogeneous(True)
        tab_bar.get_style_context().add_class('xattendo-settings-tabs')
        for tab_id in ('general', 'goals', 'alerts', 'about'):
            btn = Gtk.Button()
            btn.get_style_context().add_class('xattendo-settings-tab-btn')
            btn.connect('clicked', lambda _b, tid=tab_id: self._switch_tab(tid))
            tab_bar.pack_start(btn, True, True, 0)
            self._tab_buttons[tab_id] = btn
        self.pack_start(tab_bar, False, False, 0)

        # Scrollable Tab Stack
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_propagate_natural_height(True)
        scrolled.set_min_content_height(300)
        scrolled.set_max_content_height(370)
        scrolled.set_vexpand(True)
        self.pack_start(scrolled, True, True, 0)

        self.settings_stack = Gtk.Stack()
        self.settings_stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.settings_stack.set_vhomogeneous(False)
        self.settings_stack.add_named(self._build_general_tab(), 'general')
        self.settings_stack.add_named(self._build_goals_tab(), 'goals')
        self.settings_stack.add_named(self._build_alerts_tab(), 'alerts')
        self.settings_stack.add_named(self._build_about_tab(), 'about')
        scrolled.add(self.settings_stack)

        # Action Footer: Cancel / Save (above Overview | Settings bar)
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.get_style_context().add_class('xattendo-settings-footer')

        self.cancel_btn = Gtk.Button()
        self.cancel_btn.get_style_context().add_class('xattendo-btn')
        self.cancel_btn.connect('clicked', self._on_cancel_clicked)

        self.save_btn = Gtk.Button()
        self.save_btn.get_style_context().add_class('xattendo-btn-primary')
        self.save_btn.connect('clicked', self._on_save_clicked)

        footer.pack_end(self.save_btn, False, False, 0)
        footer.pack_end(self.cancel_btn, False, False, 0)
        self.pack_end(footer, False, False, 0)

        self._switch_tab('general')
        self._sync_from_config()

    def _get_parent_window(self) -> Optional[Gtk.Window]:
        if self._get_parent_window_cb is not None:
            return self._get_parent_window_cb()
        toplevel = self.get_toplevel()
        return toplevel if isinstance(toplevel, Gtk.Window) else None

    def _lang(self) -> str:
        return normalize_lang(self.config_service.config.language)

    @staticmethod
    def _make_divider() -> Gtk.Box:
        div = Gtk.Box()
        div.get_style_context().add_class('xattendo-hero-divider')
        return div

    def _switch_tab(self, tab_id: str) -> None:
        self._active_tab = tab_id
        self.settings_stack.set_visible_child_name(tab_id)
        for tid, btn in self._tab_buttons.items():
            ctx = btn.get_style_context()
            if tid == tab_id:
                ctx.add_class('active')
            else:
                ctx.remove_class('active')
        self.header_sub_lbl.set_text(tr(self._lang(), f'settings_sub_{tab_id}'))

    @staticmethod
    def _set_disclosure_open(
        btn: Gtk.Button,
        chevron_lbl: Gtk.Label,
        revealer: Gtk.Revealer,
        open_state: bool,
    ) -> None:
        revealer.set_reveal_child(bool(open_state))
        ctx = btn.get_style_context()
        if open_state:
            ctx.add_class('expanded')
            chevron_lbl.set_text('⌄')
        else:
            ctx.remove_class('expanded')
            chevron_lbl.set_text('›')

    def _build_disclosure_row(
        self,
        content: Gtk.Widget,
        on_toggled: Optional[Callable[[bool], None]] = None,
    ) -> Tuple[Gtk.Box, Gtk.Button, Gtk.Label, Gtk.Label, Gtk.Label, Gtk.Revealer]:
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        btn = Gtk.Button()
        btn.get_style_context().add_class('xattendo-disclosure-btn')
        btn.set_halign(Gtk.Align.FILL)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_lbl = Gtk.Label(xalign=0)
        title_lbl.get_style_context().add_class('xattendo-disclosure-title')
        summary_lbl = Gtk.Label(xalign=1)
        summary_lbl.get_style_context().add_class('xattendo-disclosure-summary')
        summary_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        chevron_lbl = Gtk.Label(label='›')
        chevron_lbl.get_style_context().add_class('xattendo-disclosure-chevron')
        chevron_lbl.set_valign(Gtk.Align.CENTER)

        row.pack_start(title_lbl, True, True, 0)
        row.pack_end(chevron_lbl, False, False, 0)
        row.pack_end(summary_lbl, False, False, 4)
        btn.add(row)

        inner_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        inner_wrap.set_margin_top(8)
        inner_wrap.add(content)

        revealer = Gtk.Revealer()
        revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        revealer.set_transition_duration(160)
        revealer.set_reveal_child(False)
        revealer.add(inner_wrap)

        def _toggle(_b: Gtk.Button) -> None:
            new_state = not revealer.get_reveal_child()
            self._set_disclosure_open(btn, chevron_lbl, revealer, new_state)
            if on_toggled is not None:
                on_toggled(new_state)

        btn.connect('clicked', _toggle)
        wrap.pack_start(btn, False, False, 0)
        wrap.pack_start(revealer, False, False, 0)
        self._disclosures.append((btn, chevron_lbl, revealer))
        return (wrap, btn, title_lbl, summary_lbl, chevron_lbl, revealer)

    @staticmethod
    def _style_segmented_buttons(mapping: Dict[object, Gtk.Button], active_key: object) -> None:
        for key, btn in mapping.items():
            ctx = btn.get_style_context()
            if key == active_key:
                ctx.add_class('active')
            else:
                ctx.remove_class('active')

    # ------------------------------------------------------------------
    # Tab 1: General (Accounts, Language, Top Bar & Display)
    # ------------------------------------------------------------------
    def _build_general_tab(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(14)
        page.pack_start(self._build_accounts_section(), False, False, 0)
        page.pack_start(self._build_language_section(), False, False, 0)
        page.pack_start(self._build_display_section(), False, False, 0)
        return page

    def _build_accounts_section(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class('xattendo-section')

        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.acc_sec_title = Gtk.Label(xalign=0)
        self.acc_sec_title.get_style_context().add_class('xattendo-section-title')
        self.acc_synced_lbl = Gtk.Label(xalign=1)
        self.acc_synced_lbl.get_style_context().add_class('xattendo-hint')
        hdr_row.pack_start(self.acc_sec_title, True, True, 0)
        hdr_row.pack_end(self.acc_synced_lbl, False, False, 0)
        box.pack_start(hdr_row, False, False, 0)

        # Single-line compact status row: 42 Intra ● Linked   Attendo ● Linked
        status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        intra_grp = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        intra_name_lbl = Gtk.Label(label='42 Intra', xalign=0)
        intra_name_lbl.get_style_context().add_class('xattendo-field-label')
        self.intra_dot_lbl = Gtk.Label(label='●')
        self.intra_dot_lbl.get_style_context().add_class('xattendo-account-dot')
        self.intra_status_lbl = Gtk.Label(xalign=0)
        self.intra_status_lbl.get_style_context().add_class('xattendo-account-state')
        intra_grp.pack_start(intra_name_lbl, False, False, 0)
        intra_grp.pack_start(self.intra_dot_lbl, False, False, 0)
        intra_grp.pack_start(self.intra_status_lbl, False, False, 0)

        att_grp = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        att_name_lbl = Gtk.Label(label='Attendo', xalign=0)
        att_name_lbl.get_style_context().add_class('xattendo-field-label')
        self.attendo_dot_lbl = Gtk.Label(label='●')
        self.attendo_dot_lbl.get_style_context().add_class('xattendo-account-dot')
        self.attendo_status_lbl = Gtk.Label(xalign=0)
        self.attendo_status_lbl.get_style_context().add_class('xattendo-account-state')
        att_grp.pack_start(att_name_lbl, False, False, 0)
        att_grp.pack_start(self.attendo_dot_lbl, False, False, 0)
        att_grp.pack_start(self.attendo_status_lbl, False, False, 0)

        status_row.pack_start(intra_grp, False, False, 0)
        status_row.pack_start(att_grp, False, False, 4)
        box.pack_start(status_row, False, False, 0)

        # Full-width white primary CTA: Sync Now
        self.sync_now_btn = Gtk.Button()
        self.sync_now_btn.get_style_context().add_class('xattendo-btn-sync')
        self.sync_now_btn.connect('clicked', lambda *_: self.on_sync_accounts())
        box.pack_start(self.sync_now_btn, False, False, 2)

        # Disclosure 1: Sign in & auto-sync (every X s/m)
        sync_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.web_login_btn = Gtk.Button()
        self.web_login_btn.get_style_context().add_class('xattendo-btn')
        self.web_login_btn.connect('clicked', self._on_web_login_clicked)
        sync_body.pack_start(self.web_login_btn, False, False, 0)

        int_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.refresh_int_lbl = Gtk.Label(xalign=0)
        self.refresh_int_lbl.get_style_context().add_class('xattendo-field-label')
        self.refresh_combo = Gtk.ComboBoxText()
        self.refresh_combo.connect('changed', lambda *_: self._refresh_acc_sync_summary())
        int_row.pack_start(self.refresh_int_lbl, True, True, 0)
        int_row.pack_end(self.refresh_combo, False, False, 0)
        sync_body.pack_start(int_row, False, False, 0)

        # Nested Disclosure 2: Browser & cookies
        adv_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.browser_lbl = Gtk.Label(xalign=0)
        self.browser_lbl.get_style_context().add_class('xattendo-hint')
        adv_body.pack_start(self.browser_lbl, False, False, 0)

        self.browser_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.browser_row.set_homogeneous(True)
        for b in VALID_BROWSERS:
            btn = Gtk.Button()
            btn.get_style_context().add_class('xattendo-btn')
            btn.connect('clicked', lambda _b, br=b: self._select_browser(br))
            self.browser_row.pack_start(btn, True, True, 0)
            self._browser_buttons[b] = btn
        adv_body.pack_start(self.browser_row, False, False, 0)

        self.period_start_day_lbl = Gtk.Label(xalign=0)
        self.period_start_day_lbl.get_style_context().add_class('xattendo-hint')
        adv_body.pack_start(self.period_start_day_lbl, False, False, 0)

        self.period_day_row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.period_day_row1.set_homogeneous(True)
        for wd in (None, 0, 1, 2):
            btn = Gtk.Button()
            btn.connect('clicked', lambda _b, w=wd: self._select_period_start_day(w))
            self.period_day_row1.pack_start(btn, True, True, 0)
            self._period_day_buttons[wd] = btn
        adv_body.pack_start(self.period_day_row1, False, False, 0)

        self.period_day_row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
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

        (
            acc_adv_wrap,
            self.acc_adv_btn,
            self.acc_adv_title_lbl,
            self.acc_adv_summary_lbl,
            self.acc_adv_chev_lbl,
            self.acc_adv_revealer,
        ) = self._build_disclosure_row(adv_body)
        sync_body.pack_start(acc_adv_wrap, False, False, 0)

        (
            acc_sync_wrap,
            self.acc_sync_btn,
            self.acc_sync_title_lbl,
            self.acc_sync_summary_lbl,
            self.acc_sync_chev_lbl,
            self.acc_sync_revealer,
        ) = self._build_disclosure_row(sync_body)
        box.pack_start(acc_sync_wrap, False, False, 0)
        return box

    def _build_language_section(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class('xattendo-section')

        self.lang_sec_title = Gtk.Label(xalign=0)
        self.lang_sec_title.get_style_context().add_class('xattendo-section-title')
        box.pack_start(self.lang_sec_title, False, False, 0)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.lang_field_lbl = Gtk.Label(xalign=0)
        self.lang_field_lbl.get_style_context().add_class('xattendo-field-label')
        row.pack_start(self.lang_field_lbl, True, True, 0)

        self.lang_seg_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.lang_seg_box.set_homogeneous(True)
        self.lang_seg_box.get_style_context().add_class('xattendo-segmented')
        for code, title in (('en', 'English'), ('fr', 'Français'), ('ar', 'العربية')):
            btn = Gtk.Button(label=title)
            btn.get_style_context().add_class('xattendo-seg-btn')
            btn.connect('clicked', lambda _b, c=code: self._on_language_selected(c))
            self.lang_seg_box.pack_start(btn, True, True, 0)
            self._lang_buttons[code] = btn
        row.pack_end(self.lang_seg_box, False, False, 0)
        box.pack_start(row, False, False, 0)
        return box

    def _build_display_section(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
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

        notif_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.notif_lbl = Gtk.Label(xalign=0)
        self.notif_lbl.get_style_context().add_class('xattendo-field-label')
        self.notif_switch = Gtk.Switch()
        self.notif_switch.connect('notify::active', lambda sw, *_: self._sync_notif_sensitivity())
        notif_row.pack_start(self.notif_lbl, True, True, 0)
        notif_row.pack_end(self.notif_switch, False, False, 0)
        box.pack_start(notif_row, False, False, 0)

        # Disclosure: Advanced (Bar position, Pill display, Notification details)
        adv_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        pos_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.bar_pos_lbl = Gtk.Label(xalign=0)
        self.bar_pos_lbl.get_style_context().add_class('xattendo-field-label')
        pos_row.pack_start(self.bar_pos_lbl, True, True, 0)
        self.preset_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.preset_row.set_homogeneous(True)
        self.preset_row.get_style_context().add_class('xattendo-segmented')
        for preset in ('left', 'center_right', 'right'):
            btn = Gtk.Button()
            btn.get_style_context().add_class('xattendo-seg-btn')
            btn.connect('clicked', lambda _b, p=preset: self._on_preset_clicked(p))
            self.preset_row.pack_start(btn, True, True, 0)
            self._preset_buttons[preset] = btn
        pos_row.pack_end(self.preset_row, False, False, 0)
        adv_body.pack_start(pos_row, False, False, 0)

        disp_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.pill_mode_lbl = Gtk.Label(xalign=0)
        self.pill_mode_lbl.get_style_context().add_class('xattendo-field-label')
        disp_row.pack_start(self.pill_mode_lbl, True, True, 0)
        self.pill_mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.pill_mode_row.set_homogeneous(True)
        self.pill_mode_row.get_style_context().add_class('xattendo-segmented')
        for mode in VALID_PILL_MODES:
            btn = Gtk.Button()
            btn.get_style_context().add_class('xattendo-seg-btn')
            btn.connect('clicked', lambda _b, m=mode: self._select_pill_mode(m))
            self.pill_mode_row.pack_start(btn, True, True, 0)
            self._mode_buttons[mode] = btn
        disp_row.pack_end(self.pill_mode_row, False, False, 0)
        adv_body.pack_start(disp_row, False, False, 0)

        adv_body.pack_start(self._make_divider(), False, False, 0)

        self.notif_details_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        goal_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.goal_notify_lbl = Gtk.Label(xalign=0)
        self.goal_notify_lbl.get_style_context().add_class('xattendo-field-label')
        self.goal_notify_switch = Gtk.Switch()
        goal_row.pack_start(self.goal_notify_lbl, True, True, 0)
        goal_row.pack_end(self.goal_notify_switch, False, False, 0)
        self.notif_details_box.pack_start(goal_row, False, False, 0)

        almost_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.almost_lbl = Gtk.Label(xalign=0)
        self.almost_lbl.get_style_context().add_class('xattendo-field-label')
        self.almost_switch = Gtk.Switch()
        self.almost_switch.connect('notify::active', lambda sw, *_: self.almost_spin.set_sensitive(sw.get_active()))
        almost_row.pack_start(self.almost_lbl, True, True, 0)
        almost_row.pack_end(self.almost_switch, False, False, 0)
        self.notif_details_box.pack_start(almost_row, False, False, 0)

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
        self.notif_details_box.pack_start(min_row, False, False, 0)

        adv_body.pack_start(self.notif_details_box, False, False, 0)

        (
            display_adv_wrap,
            self.display_adv_btn,
            self.display_adv_title_lbl,
            self.display_adv_summary_lbl,
            self.display_adv_chev_lbl,
            self.display_adv_revealer,
        ) = self._build_disclosure_row(adv_body)
        box.pack_start(display_adv_wrap, False, False, 0)
        return box

    # ------------------------------------------------------------------
    # Tab 2: Goals (Daily Target + On-Demand Day Editor + Off Days)
    # ------------------------------------------------------------------
    def _build_goals_tab(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(14)

        # DAILY TARGET card
        target_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        target_card.get_style_context().add_class('xattendo-section')

        t_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.daily_target_sec_lbl = Gtk.Label(xalign=0)
        self.daily_target_sec_lbl.get_style_context().add_class('xattendo-section-title')
        self.reset_all_auto_btn = Gtk.Button()
        self.reset_all_auto_btn.get_style_context().add_class('xattendo-flat-link')
        self.reset_all_auto_btn.set_no_show_all(True)
        self.reset_all_auto_btn.connect('clicked', self._on_reset_all_to_auto)
        t_hdr.pack_start(self.daily_target_sec_lbl, True, True, 0)
        t_hdr.pack_end(self.reset_all_auto_btn, False, False, 0)
        target_card.pack_start(t_hdr, False, False, 0)

        # Default target row
        def_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        def_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.default_target_lbl = Gtk.Label(xalign=0)
        self.default_target_lbl.get_style_context().add_class('xattendo-field-label')
        self.default_target_sub_lbl = Gtk.Label(xalign=0)
        self.default_target_sub_lbl.get_style_context().add_class('xattendo-hint')
        def_col.pack_start(self.default_target_lbl, False, False, 0)
        def_col.pack_start(self.default_target_sub_lbl, False, False, 0)
        def_row.pack_start(def_col, True, True, 0)

        def_right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.default_target_stepper = DurationStepper(
            initial_minutes=DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
            step_minutes=15,
            on_changed=self._on_default_target_changed,
        )
        hm_hint1 = Gtk.Label(label='h:m')
        hm_hint1.get_style_context().add_class('xattendo-hint')
        def_right.pack_start(self.default_target_stepper, False, False, 0)
        def_right.pack_start(hm_hint1, False, False, 0)
        def_row.pack_end(def_right, False, False, 0)
        target_card.pack_start(def_row, False, False, 0)

        # 7 Day Tiles (Mon..Sun)
        self.goal_days_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.goal_days_row.set_homogeneous(True)
        for wd in range(7):
            tile_btn = Gtk.Button()
            tile_btn.get_style_context().add_class('xattendo-day-tile')
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            col.set_halign(Gtk.Align.CENTER)
            name_lbl = Gtk.Label()
            name_lbl.get_style_context().add_class('xattendo-day-tile-name')
            val_lbl = Gtk.Label(label='4h 00')
            val_lbl.set_direction(Gtk.TextDirection.LTR)
            val_lbl.get_style_context().add_class('xattendo-day-tile-val')
            dot_lbl = Gtk.Label(label='•')
            dot_lbl.get_style_context().add_class('xattendo-day-tile-dot')
            col.pack_start(name_lbl, False, False, 0)
            col.pack_start(val_lbl, False, False, 0)
            col.pack_start(dot_lbl, False, False, 0)
            tile_btn.add(col)
            tile_btn.connect('clicked', lambda _b, w=wd: self._select_goal_day(w))
            self.goal_days_row.pack_start(tile_btn, True, True, 0)
            self._goal_day_tiles[wd] = (tile_btn, name_lbl, val_lbl, dot_lbl)
        target_card.pack_start(self.goal_days_row, False, False, 2)

        # Hint shown when no day tile is selected
        self.goals_tap_hint_lbl = Gtk.Label(xalign=0)
        self.goals_tap_hint_lbl.set_line_wrap(True)
        self.goals_tap_hint_lbl.set_max_width_chars(46)
        self.goals_tap_hint_lbl.set_no_show_all(True)
        self.goals_tap_hint_lbl.get_style_context().add_class('xattendo-hint')
        target_card.pack_start(self.goals_tap_hint_lbl, False, False, 0)

        # Selected-day override inset box inside Revealer (shown only when a day is tapped)
        day_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        day_box.get_style_context().add_class('xattendo-inset-card')

        day_t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.selected_day_target_lbl = Gtk.Label(xalign=0)
        self.selected_day_target_lbl.get_style_context().add_class('xattendo-field-label')
        day_t_row.pack_start(self.selected_day_target_lbl, True, True, 0)

        day_t_right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.day_target_stepper = DurationStepper(
            initial_minutes=DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
            step_minutes=15,
            on_changed=self._on_selected_day_target_changed,
        )
        hm_hint2 = Gtk.Label(label='h:m')
        hm_hint2.get_style_context().add_class('xattendo-hint')
        day_t_right.pack_start(self.day_target_stepper, False, False, 0)
        day_t_right.pack_start(hm_hint2, False, False, 0)
        day_t_row.pack_end(day_t_right, False, False, 0)
        day_box.pack_start(day_t_row, False, False, 0)

        day_off_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.day_off_lbl = Gtk.Label(xalign=0)
        self.day_off_lbl.get_style_context().add_class('xattendo-field-label')
        self.day_off_switch = Gtk.Switch()
        self.day_off_switch.connect('notify::active', self._on_day_off_toggled)
        day_off_row.pack_start(self.day_off_lbl, True, True, 0)
        day_off_row.pack_end(self.day_off_switch, False, False, 0)
        day_box.pack_start(day_off_row, False, False, 0)

        day_links_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.copy_workdays_btn = Gtk.Button()
        self.copy_workdays_btn.get_style_context().add_class('xattendo-flat-link')
        self.copy_workdays_btn.connect('clicked', self._on_copy_to_workdays)
        self.reset_auto_btn = Gtk.Button()
        self.reset_auto_btn.get_style_context().add_class('xattendo-flat-muted')
        self.reset_auto_btn.connect('clicked', self._on_reset_day_to_auto)
        day_links_row.pack_start(self.copy_workdays_btn, False, False, 0)
        day_links_row.pack_end(self.reset_auto_btn, False, False, 0)
        day_box.pack_start(day_links_row, False, False, 0)

        self.day_editor_revealer = Gtk.Revealer()
        self.day_editor_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.day_editor_revealer.set_transition_duration(160)
        self.day_editor_revealer.set_reveal_child(False)
        self.day_editor_revealer.add(day_box)
        target_card.pack_start(self.day_editor_revealer, False, False, 0)

        page.pack_start(target_card, False, False, 0)

        # OFF DAYS card
        off_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        off_card.get_style_context().add_class('xattendo-section')

        self.off_days_sec_lbl = Gtk.Label(xalign=0)
        self.off_days_sec_lbl.get_style_context().add_class('xattendo-section-title')
        off_card.pack_start(self.off_days_sec_lbl, False, False, 0)

        off_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)

        wk_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.weekly_off_lbl = Gtk.Label(xalign=0)
        self.weekly_off_lbl.get_style_context().add_class('xattendo-field-label')
        wk_row.pack_start(self.weekly_off_lbl, True, True, 0)
        self.weekly_off_chips_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        wk_row.pack_end(self.weekly_off_chips_box, False, False, 0)
        off_body.pack_start(wk_row, False, False, 0)

        skip_p_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        skip_p_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.skip_off_period_lbl = Gtk.Label(xalign=0)
        self.skip_off_period_lbl.get_style_context().add_class('xattendo-field-label')
        self.skip_off_period_sub_lbl = Gtk.Label(xalign=0)
        self.skip_off_period_sub_lbl.get_style_context().add_class('xattendo-hint')
        skip_p_col.pack_start(self.skip_off_period_lbl, False, False, 0)
        skip_p_col.pack_start(self.skip_off_period_sub_lbl, False, False, 0)
        skip_p_row.pack_start(skip_p_col, True, True, 0)
        self.skip_off_in_period_switch = Gtk.Switch()
        self.skip_off_in_period_switch.connect('notify::active', lambda *_: self._refresh_goals_ui())
        skip_p_row.pack_end(self.skip_off_in_period_switch, False, False, 0)
        off_body.pack_start(skip_p_row, False, False, 0)

        sil_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.silence_idle_off_lbl = Gtk.Label(xalign=0)
        self.silence_idle_off_lbl.get_style_context().add_class('xattendo-field-label')
        self.silence_idle_off_days_switch = Gtk.Switch()
        sil_row.pack_start(self.silence_idle_off_lbl, True, True, 0)
        sil_row.pack_end(self.silence_idle_off_days_switch, False, False, 0)
        off_body.pack_start(sil_row, False, False, 0)

        one_off_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.one_off_dates_lbl = Gtk.Label(xalign=0)
        self.one_off_dates_lbl.get_style_context().add_class('xattendo-hint')
        one_off_row.pack_start(self.one_off_dates_lbl, False, False, 0)

        self.one_off_chips_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        one_off_row.pack_start(self.one_off_chips_box, True, True, 2)

        self.add_date_btn = Gtk.Button()
        self.add_date_btn.get_style_context().add_class('xattendo-date-add-btn')
        self.add_date_btn.connect('clicked', self._on_add_date_clicked)
        one_off_row.pack_end(self.add_date_btn, False, False, 0)
        off_body.pack_start(one_off_row, False, False, 0)

        (
            off_days_wrap,
            self.off_days_btn,
            self.off_days_title_lbl,
            self.off_days_summary_lbl,
            self.off_days_chev_lbl,
            self.off_days_revealer,
        ) = self._build_disclosure_row(off_body)
        off_card.pack_start(off_days_wrap, False, False, 0)

        self.goals_summary_lbl = Gtk.Label(xalign=0)
        self.goals_summary_lbl.get_style_context().add_class('xattendo-period-summary-bar')
        off_card.pack_start(self.goals_summary_lbl, False, False, 2)

        self.goals_limit_lbl = Gtk.Label(xalign=0)
        self.goals_limit_lbl.set_line_wrap(True)
        self.goals_limit_lbl.set_max_width_chars(46)
        self.goals_limit_lbl.set_no_show_all(True)
        self.goals_limit_lbl.get_style_context().add_class('xattendo-goals-warning')
        off_card.pack_start(self.goals_limit_lbl, False, False, 0)

        page.pack_start(off_card, False, False, 0)
        return page

    # ------------------------------------------------------------------
    # Tab 3: Alerts (Pre-Lock Flash, Screen Overlay, Sound)
    # ------------------------------------------------------------------
    def _build_alerts_tab(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(14)

        # PRE-LOCK IDLE FLASH card
        flash_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        flash_card.get_style_context().add_class('xattendo-section')

        self.prelock_sec_lbl = Gtk.Label(xalign=0)
        self.prelock_sec_lbl.get_style_context().add_class('xattendo-section-title')
        flash_card.pack_start(self.prelock_sec_lbl, False, False, 0)

        flash_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.idle_flash_lbl = Gtk.Label(xalign=0)
        self.idle_flash_lbl.get_style_context().add_class('xattendo-field-label')
        self.idle_flash_switch = Gtk.Switch()
        self.idle_flash_switch.connect('notify::active', self._on_idle_flash_toggled)
        flash_row.pack_start(self.idle_flash_lbl, True, True, 0)
        flash_row.pack_end(self.idle_flash_switch, False, False, 0)
        flash_card.pack_start(flash_row, False, False, 0)

        self.idle_flash_off_hint_lbl = Gtk.Label(xalign=0)
        self.idle_flash_off_hint_lbl.set_line_wrap(True)
        self.idle_flash_off_hint_lbl.set_max_width_chars(46)
        self.idle_flash_off_hint_lbl.set_no_show_all(True)
        self.idle_flash_off_hint_lbl.get_style_context().add_class('xattendo-hint')
        flash_card.pack_start(self.idle_flash_off_hint_lbl, False, False, 0)

        # Master toggle revealer for Pre-Lock Idle Flash
        idle_time_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.idle_after_lbl = Gtk.Label(xalign=0)
        self.idle_after_lbl.get_style_context().add_class('xattendo-field-label')
        idle_time_row.pack_start(self.idle_after_lbl, True, True, 0)

        self.idle_time_inputs_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        max_idle_min = MAX_IDLE_FLASH_SECONDS // 60
        min_adj = Gtk.Adjustment(value=DEFAULT_IDLE_FLASH_SECONDS // 60, lower=0, upper=max_idle_min, step_increment=1, page_increment=1)
        self.idle_min_spin = Gtk.SpinButton(adjustment=min_adj, numeric=True)
        self.idle_min_spin.set_width_chars(2)
        self.idle_min_spin.connect('value-changed', self._on_idle_time_changed)
        self.idle_min_unit_lbl = Gtk.Label(xalign=0)
        self.idle_min_unit_lbl.get_style_context().add_class('xattendo-hint')

        sec_adj = Gtk.Adjustment(value=DEFAULT_IDLE_FLASH_SECONDS % 60, lower=0, upper=59, step_increment=5, page_increment=15)
        self.idle_sec_spin = Gtk.SpinButton(adjustment=sec_adj, numeric=True)
        self.idle_sec_spin.set_width_chars(2)
        self.idle_sec_spin.connect('value-changed', self._on_idle_time_changed)
        self.idle_sec_unit_lbl = Gtk.Label(xalign=0)
        self.idle_sec_unit_lbl.get_style_context().add_class('xattendo-hint')

        self.idle_time_inputs_box.pack_start(self.idle_min_spin, False, False, 0)
        self.idle_time_inputs_box.pack_start(self.idle_min_unit_lbl, False, False, 2)
        self.idle_time_inputs_box.pack_start(self.idle_sec_spin, False, False, 2)
        self.idle_time_inputs_box.pack_start(self.idle_sec_unit_lbl, False, False, 0)
        idle_time_row.pack_end(self.idle_time_inputs_box, False, False, 0)

        (
            idle_trig_wrap,
            self.idle_trigger_btn,
            self.idle_trigger_title_lbl,
            self.idle_trigger_summary_lbl,
            self.idle_trigger_chev_lbl,
            self.idle_trigger_revealer,
        ) = self._build_disclosure_row(idle_time_row)

        self.idle_flash_revealer = Gtk.Revealer()
        self.idle_flash_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.idle_flash_revealer.set_transition_duration(160)
        self.idle_flash_revealer.set_reveal_child(False)
        self.idle_flash_revealer.add(idle_trig_wrap)
        flash_card.pack_start(self.idle_flash_revealer, False, False, 0)
        page.pack_start(flash_card, False, False, 0)

        # SCREEN OVERLAY card
        self.overlay_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.overlay_card.get_style_context().add_class('xattendo-section')

        self.overlay_sec_lbl = Gtk.Label(xalign=0)
        self.overlay_sec_lbl.get_style_context().add_class('xattendo-section-title')
        self.overlay_card.pack_start(self.overlay_sec_lbl, False, False, 0)

        ov_toggle_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.idle_overlay_lbl = Gtk.Label(xalign=0)
        self.idle_overlay_lbl.get_style_context().add_class('xattendo-field-label')
        self.idle_overlay_switch = Gtk.Switch()
        self.idle_overlay_switch.connect(
            'notify::active',
            lambda sw, *_: self.overlay_controls_revealer.set_reveal_child(sw.get_active()),
        )
        ov_toggle_row.pack_start(self.idle_overlay_lbl, True, True, 0)
        ov_toggle_row.pack_end(self.idle_overlay_switch, False, False, 0)
        self.overlay_card.pack_start(ov_toggle_row, False, False, 0)

        self.idle_overlay_style_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        # Size presets row
        size_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.idle_size_lbl = Gtk.Label(xalign=0)
        self.idle_size_lbl.get_style_context().add_class('xattendo-hint')
        size_row.pack_start(self.idle_size_lbl, True, True, 0)

        self.overlay_size_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.overlay_size_seg.set_homogeneous(True)
        self.overlay_size_seg.get_style_context().add_class('xattendo-segmented')
        for key, pct in OVERLAY_SIZE_PRESETS:
            btn = Gtk.Button()
            btn.get_style_context().add_class('xattendo-seg-btn')
            btn.connect('clicked', lambda _b, p=pct: self.idle_overlay_size_scale.set_value(p))
            self.overlay_size_seg.pack_start(btn, True, True, 0)
            self._overlay_size_preset_buttons[key] = btn
        size_row.pack_end(self.overlay_size_seg, False, False, 0)
        self.idle_overlay_style_box.pack_start(size_row, False, False, 0)

        # Color row (6 circular dots + custom)
        color_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.idle_color_lbl = Gtk.Label(xalign=0)
        self.idle_color_lbl.get_style_context().add_class('xattendo-hint')
        color_row.pack_start(self.idle_color_lbl, True, True, 0)

        self.idle_color_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for hex_col in IDLE_OVERLAY_PRESET_COLORS:
            btn = Gtk.Button()
            btn.get_style_context().add_class('xattendo-color-circle')
            btn.set_tooltip_text(hex_col)
            btn.add(self._make_color_dot(hex_col))
            btn.connect('clicked', lambda _b, c=hex_col: self._select_overlay_color(c))
            self.idle_color_row.pack_start(btn, False, False, 0)
            self._overlay_color_buttons[hex_col] = btn

        self.idle_custom_color_btn = Gtk.Button()
        self.idle_custom_color_btn.get_style_context().add_class('xattendo-color-swatch')
        custom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._custom_color_dot = self._make_color_dot(DEFAULT_IDLE_OVERLAY_COLOR)
        self.idle_custom_color_lbl = Gtk.Label()
        custom_box.pack_start(self._custom_color_dot, False, False, 0)
        custom_box.pack_start(self.idle_custom_color_lbl, False, False, 0)
        self.idle_custom_color_btn.add(custom_box)
        self.idle_custom_color_btn.connect('clicked', self._on_custom_color_clicked)
        self.idle_color_row.pack_start(self.idle_custom_color_btn, False, False, 0)
        color_row.pack_end(self.idle_color_row, False, False, 0)
        self.idle_overlay_style_box.pack_start(color_row, False, False, 0)

        # Disclosure: More options (opacity, custom size, position/preview when <100%, Preview overlay)
        more_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        opacity_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.idle_opacity_lbl = Gtk.Label(xalign=0)
        self.idle_opacity_lbl.get_style_context().add_class('xattendo-hint')
        opacity_row.pack_start(self.idle_opacity_lbl, False, False, 0)

        opacity_adj = Gtk.Adjustment(
            value=round(DEFAULT_IDLE_OVERLAY_OPACITY * 100),
            lower=round(MIN_IDLE_OVERLAY_OPACITY * 100),
            upper=round(MAX_IDLE_OVERLAY_OPACITY * 100),
            step_increment=5,
            page_increment=10,
        )
        self.idle_opacity_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=opacity_adj)
        self.idle_opacity_scale.set_digits(0)
        self.idle_opacity_scale.set_draw_value(False)
        self.idle_opacity_scale.set_hexpand(True)
        self.idle_opacity_scale.connect('value-changed', self._on_opacity_changed)
        opacity_row.pack_start(self.idle_opacity_scale, True, True, 0)

        self.idle_opacity_val_lbl = Gtk.Label(label='25%', xalign=1)
        self.idle_opacity_val_lbl.set_width_chars(4)
        self.idle_opacity_val_lbl.get_style_context().add_class('xattendo-mono-sm')
        opacity_row.pack_end(self.idle_opacity_val_lbl, False, False, 0)
        more_body.pack_start(opacity_row, False, False, 0)

        cust_size_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.overlay_custom_lbl = Gtk.Label(xalign=0)
        self.overlay_custom_lbl.get_style_context().add_class('xattendo-hint')
        cust_size_row.pack_start(self.overlay_custom_lbl, False, False, 0)

        size_adj = Gtk.Adjustment(
            value=DEFAULT_IDLE_OVERLAY_SIZE_PCT,
            lower=MIN_IDLE_OVERLAY_SIZE_PCT,
            upper=MAX_IDLE_OVERLAY_SIZE_PCT,
            step_increment=5,
            page_increment=10,
        )
        self.idle_overlay_size_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=size_adj)
        self.idle_overlay_size_scale.set_digits(0)
        self.idle_overlay_size_scale.set_draw_value(False)
        self.idle_overlay_size_scale.set_hexpand(True)
        self.idle_overlay_size_scale.connect('value-changed', self._on_overlay_size_changed)
        cust_size_row.pack_start(self.idle_overlay_size_scale, True, True, 0)

        self.idle_overlay_size_val_lbl = Gtk.Label(label='100%', xalign=1)
        self.idle_overlay_size_val_lbl.set_width_chars(4)
        self.idle_overlay_size_val_lbl.get_style_context().add_class('xattendo-mono-sm')
        cust_size_row.pack_end(self.idle_overlay_size_val_lbl, False, False, 0)
        more_body.pack_start(cust_size_row, False, False, 0)

        # Conditional position & monitor preview (only revealed when custom size < 100%)
        pos_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        preview_split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        preview_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        preview_col.set_valign(Gtk.Align.CENTER)
        self.overlay_size_preview = OverlaySizePreview(
            width=116,
            height=66,
            on_position_changed=self._on_overlay_pos_dragged,
        )
        self.overlay_drag_hint_lbl = Gtk.Label()
        self.overlay_drag_hint_lbl.get_style_context().add_class('xattendo-hint')
        preview_col.pack_start(self.overlay_size_preview, False, False, 0)
        preview_col.pack_start(self.overlay_drag_hint_lbl, False, False, 0)
        preview_split.pack_start(preview_col, False, False, 0)

        self.overlay_pos_row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.overlay_pos_row.set_valign(Gtk.Align.CENTER)
        self.overlay_pos_lbl = Gtk.Label(xalign=0)
        self.overlay_pos_lbl.get_style_context().add_class('xattendo-hint')
        self.overlay_pos_row.pack_start(self.overlay_pos_lbl, False, False, 0)

        self.overlay_pos_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.overlay_pos_seg.get_style_context().add_class('xattendo-segmented')
        pos_labels = {
            'top_left': '↖',
            'top_right': '↗',
            'center': 'Center',
            'bottom_left': '↙',
            'bottom_right': '↘',
        }
        for key, px, py in OVERLAY_POSITION_PRESETS:
            btn = Gtk.Button(label=pos_labels[key])
            btn.get_style_context().add_class('xattendo-seg-btn')
            btn.connect('clicked', lambda _b, x=px, y=py: self._select_overlay_position(x, y))
            self.overlay_pos_seg.pack_start(btn, False, False, 0)
            self._overlay_pos_buttons[key] = btn
        self.overlay_pos_row.pack_start(self.overlay_pos_seg, False, False, 0)
        preview_split.pack_start(self.overlay_pos_row, True, True, 0)
        pos_box.pack_start(preview_split, False, False, 0)

        self.overlay_position_revealer = Gtk.Revealer()
        self.overlay_position_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.overlay_position_revealer.set_transition_duration(160)
        self.overlay_position_revealer.set_reveal_child(False)
        self.overlay_position_revealer.add(pos_box)
        more_body.pack_start(self.overlay_position_revealer, False, False, 0)

        self.idle_preview_btn = Gtk.Button()
        self.idle_preview_btn.get_style_context().add_class('xattendo-btn')
        self.idle_preview_btn.connect('clicked', self._on_preview_overlay_clicked)
        more_body.pack_start(self.idle_preview_btn, False, False, 0)

        (
            overlay_more_wrap,
            self.overlay_more_btn,
            self.overlay_more_title_lbl,
            self.overlay_more_summary_lbl,
            self.overlay_more_chev_lbl,
            self.overlay_more_revealer,
        ) = self._build_disclosure_row(more_body)
        self.idle_overlay_style_box.pack_start(overlay_more_wrap, False, False, 0)

        self.overlay_controls_revealer = Gtk.Revealer()
        self.overlay_controls_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.overlay_controls_revealer.set_transition_duration(160)
        self.overlay_controls_revealer.set_reveal_child(False)
        self.overlay_controls_revealer.add(self.idle_overlay_style_box)

        self.overlay_card.pack_start(self.overlay_controls_revealer, False, False, 0)

        # Dependent cards container (revealed only when Flash before auto-lock is ON)
        dependents_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        dependents_box.pack_start(self.overlay_card, False, False, 0)

        # SOUND card (pre-lock alert sound, disabled by default)
        self.sound_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.sound_card.get_style_context().add_class('xattendo-section')

        s_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.sound_sec_lbl = Gtk.Label(xalign=0)
        self.sound_sec_lbl.get_style_context().add_class('xattendo-section-title')
        self.sound_status_lbl = Gtk.Label(xalign=1)
        self.sound_status_lbl.get_style_context().add_class('xattendo-hint')
        s_hdr.pack_start(self.sound_sec_lbl, True, True, 0)
        s_hdr.pack_end(self.sound_status_lbl, False, False, 0)
        self.sound_card.pack_start(s_hdr, False, False, 0)

        sound_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.sound_lbl = Gtk.Label(xalign=0)
        self.sound_lbl.get_style_context().add_class('xattendo-field-label')
        self.sound_switch = Gtk.Switch()
        self.sound_switch.connect('notify::active', self._on_sound_toggled)
        sound_row.pack_start(self.sound_lbl, True, True, 0)
        sound_row.pack_end(self.sound_switch, False, False, 0)
        self.sound_card.pack_start(sound_row, False, False, 0)

        self.sound_hint_lbl = Gtk.Label(xalign=0)
        self.sound_hint_lbl.set_no_show_all(True)
        self.sound_hint_lbl.get_style_context().add_class('xattendo-hint')
        self.sound_card.pack_start(self.sound_hint_lbl, False, False, 0)

        self.sound_controls_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        preset_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.sound_preset_lbl = Gtk.Label(xalign=0)
        self.sound_preset_lbl.get_style_context().add_class('xattendo-hint')
        preset_row.pack_start(self.sound_preset_lbl, True, True, 0)

        self.sound_preset_combo = Gtk.ComboBoxText()
        self.sound_preset_combo.connect('changed', self._on_sound_preset_changed)
        self.sound_test_btn = Gtk.Button()
        self.sound_test_btn.get_style_context().add_class('xattendo-btn')
        self.sound_test_btn.connect('clicked', self._on_test_sound_clicked)
        preset_row.pack_end(self.sound_test_btn, False, False, 0)
        preset_row.pack_end(self.sound_preset_combo, False, False, 4)
        self.sound_controls_box.pack_start(preset_row, False, False, 0)

        vol_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.sound_vol_lbl = Gtk.Label(xalign=0)
        self.sound_vol_lbl.get_style_context().add_class('xattendo-hint')
        self.sound_volume_val_lbl = Gtk.Label(label='50%', xalign=1)
        self.sound_volume_val_lbl.get_style_context().add_class('xattendo-mono-sm')
        vol_hdr.pack_start(self.sound_vol_lbl, True, True, 0)
        vol_hdr.pack_end(self.sound_volume_val_lbl, False, False, 0)
        self.sound_controls_box.pack_start(vol_hdr, False, False, 0)

        vol_adj = Gtk.Adjustment(
            value=DEFAULT_SOUND_VOLUME,
            lower=MIN_SOUND_VOLUME,
            upper=MAX_SOUND_VOLUME,
            step_increment=5,
            page_increment=10,
        )
        self.sound_volume_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=vol_adj)
        self.sound_volume_scale.set_digits(0)
        self.sound_volume_scale.set_draw_value(False)
        self.sound_volume_scale.set_hexpand(True)
        self.sound_volume_scale.connect('value-changed', self._on_sound_volume_changed)
        self.sound_controls_box.pack_start(self.sound_volume_scale, False, False, 0)

        self.sound_controls_revealer = Gtk.Revealer()
        self.sound_controls_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.sound_controls_revealer.set_transition_duration(160)
        self.sound_controls_revealer.set_reveal_child(False)
        self.sound_controls_revealer.add(self.sound_controls_box)

        self.sound_card.pack_start(self.sound_controls_revealer, False, False, 0)
        dependents_box.pack_start(self.sound_card, False, False, 0)

        self.alerts_dependents_revealer = Gtk.Revealer()
        self.alerts_dependents_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.alerts_dependents_revealer.set_transition_duration(160)
        self.alerts_dependents_revealer.set_reveal_child(False)
        self.alerts_dependents_revealer.add(dependents_box)
        page.pack_start(self.alerts_dependents_revealer, False, False, 0)
        return page

    # ------------------------------------------------------------------
    # Tab 4: About (Version, Creator, App Maintenance)
    # ------------------------------------------------------------------
    def _build_about_tab(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(14)

        # 1. VERSION card
        upd_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        upd_card.get_style_context().add_class('xattendo-section')
        self.version_sec_lbl = Gtk.Label(xalign=0)
        self.version_sec_lbl.get_style_context().add_class('xattendo-section-title')
        upd_card.pack_start(self.version_sec_lbl, False, False, 0)

        upd_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.update_status_lbl = Gtk.Label(xalign=0)
        self.update_status_lbl.get_style_context().add_class('xattendo-field-label')
        self.update_btn = Gtk.Button()
        self.update_btn.get_style_context().add_class('xattendo-btn')
        self.update_btn.connect('clicked', self._on_update_clicked)
        upd_row.pack_start(self.update_status_lbl, True, True, 0)
        upd_row.pack_end(self.update_btn, False, False, 0)
        upd_card.pack_start(upd_row, False, False, 0)
        page.pack_start(upd_card, False, False, 0)

        # 2. CREATOR card
        self.author_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.author_card.get_style_context().add_class('xattendo-author-card')
        self.creator_sec_lbl = Gtk.Label(xalign=0)
        self.creator_sec_lbl.get_style_context().add_class('xattendo-section-title')
        self.author_card.pack_start(self.creator_sec_lbl, False, False, 0)

        c_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.author_avatar = CircularAvatar(AUTHOR_AVATAR_PATH, size=38, fallback_initials='AE')
        c_row.pack_start(self.author_avatar, False, False, 0)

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
        c_row.pack_start(info_col, True, True, 0)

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
        c_row.pack_end(self.author_github_btn, False, False, 0)
        self.author_card.pack_start(c_row, False, False, 0)
        page.pack_start(self.author_card, False, False, 0)

        # 3. APP card (collapsed Maintenance disclosure)
        app_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        app_card.get_style_context().add_class('xattendo-section')
        self.app_sec_lbl = Gtk.Label(xalign=0)
        self.app_sec_lbl.get_style_context().add_class('xattendo-section-title')
        app_card.pack_start(self.app_sec_lbl, False, False, 0)

        maint_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row1.set_homogeneous(True)
        self.guide_btn = Gtk.Button()
        self.guide_btn.get_style_context().add_class('xattendo-btn')
        self.guide_btn.connect('clicked', self._on_guide_clicked)
        self.reset_pos_btn = Gtk.Button()
        self.reset_pos_btn.get_style_context().add_class('xattendo-btn')
        self.reset_pos_btn.connect('clicked', lambda *_: self.on_reset_position())
        row1.pack_start(self.guide_btn, True, True, 0)
        row1.pack_start(self.reset_pos_btn, True, True, 0)
        maint_body.pack_start(row1, False, False, 0)

        row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row2.set_homogeneous(True)
        self.reload_app_btn = Gtk.Button()
        self.reload_app_btn.get_style_context().add_class('xattendo-btn')
        self.reload_app_btn.connect('clicked', self._on_reload_clicked)
        self.quit_app_btn = Gtk.Button()
        self.quit_app_btn.get_style_context().add_class('xattendo-btn')
        self.quit_app_btn.get_style_context().add_class('xattendo-btn-danger')
        self.quit_app_btn.connect('clicked', self._on_quit_clicked)
        row2.pack_start(self.reload_app_btn, True, True, 0)
        row2.pack_start(self.quit_app_btn, True, True, 0)
        maint_body.pack_start(row2, False, False, 0)

        (
            maint_wrap,
            self.about_maint_btn,
            self.about_maint_title_lbl,
            self.about_maint_summary_lbl,
            self.about_maint_chev_lbl,
            self.about_maint_revealer,
        ) = self._build_disclosure_row(maint_body)
        app_card.pack_start(maint_wrap, False, False, 0)
        page.pack_start(app_card, False, False, 0)

        return page

    # ------------------------------------------------------------------
    # Handlers & Draft Sync
    # ------------------------------------------------------------------
    def _sync_notif_sensitivity(self) -> None:
        active = self.notif_switch.get_active()
        self.notif_details_box.set_sensitive(active)

    def _refresh_acc_sync_summary(self) -> None:
        lang = self._lang()
        raw_id = self.refresh_combo.get_active_id() or str(DEFAULT_REFRESH_INTERVAL)
        try:
            sec = int(raw_id)
        except ValueError:
            sec = DEFAULT_REFRESH_INTERVAL
        if sec < 60:
            self.acc_sync_summary_lbl.set_text(tr(lang, 'sync_summary_sec', sec=sec))
        else:
            self.acc_sync_summary_lbl.set_text(tr(lang, 'sync_summary_min', min=max(1, sec // 60)))

    def _refresh_trigger_summary(self) -> None:
        lang = self._lang()
        mins = int(self.idle_min_spin.get_value())
        secs = int(self.idle_sec_spin.get_value())
        if mins > 0 and secs > 0:
            txt = tr(lang, 'trigger_time_summary', m=mins, s=secs)
        elif mins > 0:
            txt = tr(lang, 'trigger_time_summary_m_only', m=mins)
        else:
            txt = tr(lang, 'trigger_time_summary_s_only', s=secs)
        self.idle_trigger_summary_lbl.set_text(txt)

    def _refresh_overlay_more_summary(self) -> None:
        lang = self._lang()
        pct = int(round(self.idle_opacity_scale.get_value()))
        self.overlay_more_summary_lbl.set_text(tr(lang, 'overlay_more_summary', opacity=pct))

    def _on_language_selected(self, lang: str) -> None:
        norm = normalize_lang(lang)
        if self.config_service.config.language == norm:
            return
        self.config_service.config.language = norm
        self.config_service.save(notify=True)
        self.apply_language(norm)

    def _select_pill_mode(self, mode: str) -> None:
        self._draft_mode = mode
        self._style_segmented_buttons(self._mode_buttons, mode)

    def _on_preset_clicked(self, preset: str) -> None:
        self._style_segmented_buttons(self._preset_buttons, preset)
        if self.on_top_bar_preset:
            self.on_top_bar_preset(preset)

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

    def _on_default_target_changed(self, minutes: int) -> None:
        self._draft_default_target_min = minutes
        self._draft_manual_enabled = True
        self._goals_transient_warning = ''
        self._refresh_goals_ui()

    def _on_reset_all_to_auto(self, _btn: Gtk.Button) -> None:
        if self._draft_manual_enabled:
            self._draft_manual_enabled = False
            plan = self._compute_goals_plan()
            remaining_wds = {d.weekday() for d in plan.working_dates}
            if not remaining_wds:
                remaining_wds = {wd for wd in range(7) if wd not in self._draft_off_weekdays}
            if remaining_wds and all(wd in self._draft_day_targets for wd in remaining_wds):
                self._draft_day_targets.clear()
        else:
            self._draft_day_targets.clear()
        self._goals_transient_warning = ''
        self._refresh_goals_ui()

    def _select_goal_day(self, wd: int) -> None:
        if self._selected_goal_wd == wd:
            self._selected_goal_wd = None
        else:
            self._selected_goal_wd = wd
        self._refresh_goals_ui()

    def _on_selected_day_target_changed(self, minutes: int) -> None:
        if self._syncing_day_controls or self._selected_goal_wd is None:
            return
        self._draft_day_targets[self._selected_goal_wd] = minutes
        self._goals_transient_warning = ''
        self._refresh_goals_ui()

    def _format_off_limit_message(self, reason: str, min_days: int, hrs: float) -> str:
        lang = self._lang()
        if reason == 'weekly_limit':
            return tr(
                lang,
                'goals_off_limit_weekly_fmt',
                min_days=min_days,
                target=format_compact_hours(hrs * 3600.0),
            )
        return tr(
            lang,
            'goals_off_limit_period_fmt',
            left=format_compact_hours(hrs * 3600.0),
            min_days=min_days,
        )

    def _check_can_add_off_day(
        self,
        add_weekday: Optional[int] = None,
        add_skipped_date: Optional[str] = None,
    ) -> Tuple[bool, str, int, float]:
        cfg = self.config_service.config
        return can_add_off_day(
            local=self._local_snapshot,
            linked=self._linked_state,
            fallback_target_hours=cfg.period_target_hours,
            off_weekdays=self._draft_off_weekdays,
            skipped_dates=self._draft_skipped_dates,
            skip_off_days_in_period=self.skip_off_in_period_switch.get_active(),
            add_weekday=add_weekday,
            add_skipped_date=add_skipped_date,
        )

    def _on_day_off_toggled(self, sw: Gtk.Switch, _pspec) -> None:
        if self._syncing_day_controls or self._selected_goal_wd is None:
            return
        if sw.get_active():
            allowed, reason, min_days, hrs = self._check_can_add_off_day(add_weekday=self._selected_goal_wd)
            if not allowed:
                self._syncing_day_controls = True
                try:
                    sw.set_active(False)
                finally:
                    self._syncing_day_controls = False
                self._goals_transient_warning = self._format_off_limit_message(reason, min_days, hrs)
                self._refresh_goals_ui()
                return
            self._draft_off_weekdays.add(self._selected_goal_wd)
            self._goals_transient_warning = ''
        else:
            self._draft_off_weekdays.discard(self._selected_goal_wd)
            self._goals_transient_warning = ''
        self._refresh_goals_ui()

    def _on_copy_to_workdays(self, _btn: Gtk.Button) -> None:
        val = self.day_target_stepper.get_minutes()
        self._draft_manual_enabled = True
        self._goals_transient_warning = ''
        for wd in range(7):
            if wd not in self._draft_off_weekdays:
                self._draft_day_targets[wd] = val
        self._refresh_goals_ui()

    def _on_reset_day_to_auto(self, _btn: Gtk.Button) -> None:
        if self._selected_goal_wd is not None and self._selected_goal_wd in self._draft_day_targets:
            del self._draft_day_targets[self._selected_goal_wd]
        else:
            self._draft_manual_enabled = False
            self._draft_day_targets.clear()
        self._goals_transient_warning = ''
        self._refresh_goals_ui()

    def _on_add_date_clicked(self, _btn: Gtk.Button) -> None:
        lang = self._lang()
        dialog = Gtk.Dialog(title=tr(lang, 'add_date_title'), transient_for=self._get_parent_window(), modal=True)
        dialog.get_style_context().add_class('xattendo-window')
        dialog.add_button(tr(lang, 'cancel'), Gtk.ResponseType.CANCEL)
        add_btn = dialog.add_button(tr(lang, 'add_date_confirm'), Gtk.ResponseType.OK)
        add_btn.get_style_context().add_class('xattendo-btn-primary')

        box = dialog.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)
        cal = Gtk.Calendar()
        today = campus_today()
        cal.select_month(today.month - 1, today.year)
        cal.select_day(today.day)
        box.pack_start(cal, True, True, 0)

        today_btn = Gtk.Button(label=tr(lang, 'today_btn'))
        today_btn.get_style_context().add_class('xattendo-btn')
        today_btn.connect(
            'clicked',
            lambda *_: (cal.select_month(today.month - 1, today.year), cal.select_day(today.day)),
        )
        box.pack_start(today_btn, False, False, 0)
        dialog.show_all()

        self._date_dialog_open = True
        try:
            if dialog.run() == Gtk.ResponseType.OK:
                yr, mo, dy = cal.get_date()
                iso = datetime.date(yr, mo + 1, dy).isoformat()
                if iso not in self._draft_skipped_dates:
                    allowed, reason, min_days, hrs = self._check_can_add_off_day(add_skipped_date=iso)
                    if not allowed:
                        self._goals_transient_warning = self._format_off_limit_message(reason, min_days, hrs)
                        self._refresh_goals_ui()
                    else:
                        self._draft_skipped_dates = sorted([*self._draft_skipped_dates, iso])
                        self._goals_transient_warning = ''
                        self._refresh_goals_ui()
        finally:
            dialog.destroy()
            self._date_dialog_open = False

    def _remove_skipped_date(self, iso_date: str) -> None:
        self._draft_skipped_dates = [d for d in self._draft_skipped_dates if d != iso_date]
        self._goals_transient_warning = ''
        self._refresh_goals_ui()

    def _compute_goals_plan(self) -> AutoDailyPlan:
        cfg = self.config_service.config
        return compute_auto_daily_plan(
            local=self._local_snapshot,
            linked=self._linked_state,
            fallback_target_hours=cfg.period_target_hours,
            off_weekdays=self._draft_off_weekdays,
            skipped_dates=self._draft_skipped_dates,
            skip_off_days_in_period=self.skip_off_in_period_switch.get_active(),
            manual_daily_targets=self._draft_day_targets,
        )

    def _refresh_goals_ui(self) -> None:
        lang = self._lang()
        plan = self._compute_goals_plan()
        working_days = plan.working_days
        rem_h = plan.remaining_period_hours
        per_day_h = plan.auto_per_day_hours
        auto_min = max(0, int(round(per_day_h * 60.0)))

        if self._draft_manual_enabled or self._draft_day_targets:
            self.reset_all_auto_btn.show()
        else:
            self.reset_all_auto_btn.hide()

        # Display computed auto_min in default_target_stepper when in Auto mode
        if not self._draft_manual_enabled:
            self.default_target_stepper.set_minutes(auto_min, notify=False, allow_zero=True)
        else:
            self.default_target_stepper.set_minutes(self._draft_default_target_min, notify=False)

        for wd, (btn, name_lbl, val_lbl, dot_lbl) in self._goal_day_tiles.items():
            is_off = wd in self._draft_off_weekdays
            has_override = wd in self._draft_day_targets
            eff_min = self._draft_day_targets[wd] if has_override else (
                self._draft_default_target_min if self._draft_manual_enabled else auto_min
            )
            name_lbl.set_text(tr(lang, f'wd_short_{wd}'))
            val_lbl.set_text(tr(lang, 'day_tile_off') if is_off else _format_tile_hm(eff_min))
            dot_lbl.set_text('•' if (has_override and not is_off) else ' ')
            if is_off:
                btn.set_tooltip_text(tr(lang, 'day_tile_tip_off'))
            elif has_override:
                btn.set_tooltip_text(tr(lang, 'day_tile_tip_pinned'))
            elif self._draft_manual_enabled:
                btn.set_tooltip_text(tr(lang, 'day_tile_tip_manual_default'))
            else:
                btn.set_tooltip_text(tr(lang, 'day_tile_tip_auto'))
            ctx = btn.get_style_context()
            if self._selected_goal_wd is not None and wd == self._selected_goal_wd:
                ctx.add_class('selected')
            else:
                ctx.remove_class('selected')
            if is_off:
                ctx.add_class('off')
            else:
                ctx.remove_class('off')

        sel_wd = self._selected_goal_wd
        sel_off = False
        can_off = True
        off_reason = ''
        off_min_days = 0
        off_hrs = 0.0

        if sel_wd is None:
            self.goals_tap_hint_lbl.show()
            self.day_editor_revealer.set_reveal_child(False)
        else:
            self.goals_tap_hint_lbl.hide()
            self.day_editor_revealer.set_reveal_child(True)
            sel_off = sel_wd in self._draft_off_weekdays
            fallback_min = self._draft_default_target_min if self._draft_manual_enabled else auto_min
            sel_min = self._draft_day_targets.get(sel_wd, fallback_min)
            self.selected_day_target_lbl.set_text(tr(lang, 'day_target_fmt', day=tr(lang, f'wd_full_{sel_wd}')))

            if not sel_off:
                can_off, off_reason, off_min_days, off_hrs = self._check_can_add_off_day(add_weekday=sel_wd)

            self._syncing_day_controls = True
            try:
                self.day_target_stepper.set_minutes(
                    sel_min,
                    notify=False,
                    allow_zero=(not self._draft_manual_enabled and sel_wd not in self._draft_day_targets),
                )
                self.day_target_stepper.set_sensitive(not sel_off)
                self.day_off_switch.set_active(sel_off)
                self.day_off_switch.set_sensitive(sel_off or can_off)
                if not sel_off and not can_off:
                    self.day_off_switch.set_tooltip_text(
                        self._format_off_limit_message(off_reason, off_min_days, off_hrs)
                    )
                else:
                    self.day_off_switch.set_tooltip_text('')
            finally:
                self._syncing_day_controls = False

        # Weekly off-day chips
        for child in self.weekly_off_chips_box.get_children():
            self.weekly_off_chips_box.remove(child)
        if self._draft_off_weekdays:
            for wd in sorted(self._draft_off_weekdays):
                chip = Gtk.Button(label=f"{tr(lang, f'wd_short_{wd}')} ×")
                chip.get_style_context().add_class('xattendo-date-chip')
                chip.connect(
                    'clicked',
                    lambda _b, w=wd: (
                        self._draft_off_weekdays.discard(w),
                        setattr(self, '_goals_transient_warning', ''),
                        self._refresh_goals_ui(),
                    ),
                )
                self.weekly_off_chips_box.pack_start(chip, False, False, 0)
        else:
            none_lbl = Gtk.Label(label=tr(lang, 'none_label'))
            none_lbl.get_style_context().add_class('xattendo-hint')
            self.weekly_off_chips_box.pack_start(none_lbl, False, False, 0)
        self.weekly_off_chips_box.show_all()

        # One-off date chips
        for child in self.one_off_chips_box.get_children():
            self.one_off_chips_box.remove(child)
        for iso in self._draft_skipped_dates[:3]:
            try:
                dt = datetime.date.fromisoformat(iso)
                lbl = dt.strftime('%b %-d')
            except ValueError:
                lbl = iso
            chip = Gtk.Button(label=f'{lbl} ×')
            chip.get_style_context().add_class('xattendo-date-chip')
            chip.connect('clicked', lambda _b, d=iso: self._remove_skipped_date(d))
            self.one_off_chips_box.pack_start(chip, False, False, 0)
        self.one_off_chips_box.show_all()

        # Off-days disclosure summary (e.g. "Sat, Sun · 2 dates")
        sum_parts = []
        if self._draft_off_weekdays:
            sum_parts.append(', '.join(tr(lang, f'wd_short_{wd}') for wd in sorted(self._draft_off_weekdays)))
        if self._draft_skipped_dates:
            n_dates = len(self._draft_skipped_dates)
            d_key = 'dates_count_one' if n_dates == 1 else 'dates_count_many'
            sum_parts.append(tr(lang, d_key, count=n_dates))
        self.off_days_summary_lbl.set_text(' · '.join(sum_parts) if sum_parts else tr(lang, 'none_label'))

        if not self._draft_manual_enabled and plan.pinned_weekdays and plan.unpinned_remaining_days == 0:
            summary_txt = tr(
                lang,
                'goals_period_compact_all_pinned_fmt',
                days=working_days,
                left=format_compact_hours(rem_h * 3600.0),
                planned=format_compact_hours(plan.pinned_remaining_hours * 3600.0),
            )
        else:
            summary_txt = tr(
                lang,
                'goals_period_compact_fmt',
                days=working_days,
                left=format_compact_hours(rem_h * 3600.0),
                per_day=format_compact_hours(per_day_h * 3600.0),
            )
        self.goals_summary_lbl.set_text(summary_txt)

        show_summary_warn = (not self._draft_manual_enabled and plan.exceeds_24h) or (
            working_days == 0 and rem_h > 0.0
        )
        sum_ctx = self.goals_summary_lbl.get_style_context()
        if show_summary_warn:
            sum_ctx.add_class('warning')
        else:
            sum_ctx.remove_class('warning')

        warn_msg = self._goals_transient_warning
        if not warn_msg and not self._draft_manual_enabled and plan.exceeds_24h:
            warn_msg = tr(lang, 'goals_auto_exceeds_24h_fmt', per_day=format_compact_hours(per_day_h * 3600.0))
        elif not warn_msg and sel_wd is not None and not sel_off and not can_off:
            warn_msg = self._format_off_limit_message(off_reason, off_min_days, off_hrs)

        if warn_msg:
            self.goals_limit_lbl.set_text(warn_msg)
            self.goals_limit_lbl.show()
        else:
            self.goals_limit_lbl.set_text('')
            self.goals_limit_lbl.hide()

    def _on_idle_time_changed(self, _spin: Gtk.SpinButton) -> None:
        if self._syncing_idle_time:
            return
        self._syncing_idle_time = True
        try:
            max_min = MAX_IDLE_FLASH_SECONDS // 60
            mins = int(self.idle_min_spin.get_value())
            sec_adj = self.idle_sec_spin.get_adjustment()
            if mins >= max_min:
                self.idle_min_spin.set_value(max_min)
                sec_adj.set_upper(0)
                self.idle_sec_spin.set_value(0)
            else:
                sec_adj.set_upper(59)
                if mins == 0 and int(self.idle_sec_spin.get_value()) < MIN_IDLE_FLASH_SECONDS:
                    self.idle_sec_spin.set_value(MIN_IDLE_FLASH_SECONDS)
        finally:
            self._syncing_idle_time = False
            self._refresh_trigger_summary()

    def _refresh_idle_flash_ui(self, active: bool) -> None:
        self.idle_flash_revealer.set_reveal_child(active)
        self.alerts_dependents_revealer.set_reveal_child(active)
        self.overlay_card.set_sensitive(active)
        self.sound_card.set_sensitive(active)
        if active:
            self.idle_flash_off_hint_lbl.hide()
        else:
            self.idle_flash_off_hint_lbl.show()

    def _on_idle_flash_toggled(self, sw: Gtk.Switch, _pspec) -> None:
        self._refresh_idle_flash_ui(sw.get_active())

    def _on_sound_toggled(self, sw: Gtk.Switch, _pspec) -> None:
        active = sw.get_active()
        self.sound_controls_revealer.set_reveal_child(active)
        self._refresh_sound_status_ui(active)

    def _refresh_sound_status_ui(self, active: bool) -> None:
        lang = self._lang()
        ctx = self.sound_status_lbl.get_style_context()
        if active:
            ctx.remove_class('xattendo-hint')
            ctx.add_class('xattendo-badge-on')
            self.sound_status_lbl.set_text(tr(lang, 'sound_on_badge'))
            self.sound_hint_lbl.hide()
        else:
            ctx.remove_class('xattendo-badge-on')
            ctx.add_class('xattendo-hint')
            self.sound_status_lbl.set_text(tr(lang, 'off_by_default_badge'))
            self.sound_hint_lbl.show()

    @staticmethod
    def _make_color_dot(hex_color: str) -> Gtk.DrawingArea:
        dot = Gtk.DrawingArea()
        dot.set_size_request(14, 14)
        dot.set_valign(Gtk.Align.CENTER)
        dot._dot_rgb = parse_hex_color(hex_color)  # type: ignore[attr-defined]

        def _draw(widget, ctx: cairo.Context) -> bool:
            w = float(widget.get_allocated_width())
            h = float(widget.get_allocated_height())
            r, g, b = widget._dot_rgb  # type: ignore[attr-defined]
            ctx.set_antialias(cairo.ANTIALIAS_BEST)
            ctx.set_source_rgb(r, g, b)
            ctx.arc(w / 2.0, h / 2.0, min(w, h) / 2.0 - 1.0, 0.0, 2.0 * 3.14159265)
            ctx.fill_preserve()
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.35)
            ctx.set_line_width(1.0)
            ctx.stroke()
            return False

        dot.connect('draw', _draw)
        return dot

    def _select_overlay_color(self, hex_color: str) -> None:
        norm = normalize_hex_color(hex_color, DEFAULT_IDLE_OVERLAY_COLOR)
        self._draft_overlay_color = norm
        for col, btn in self._overlay_color_buttons.items():
            ctx = btn.get_style_context()
            if col == norm:
                ctx.add_class('active')
            else:
                ctx.remove_class('active')

        is_custom = norm not in self._overlay_color_buttons
        custom_ctx = self.idle_custom_color_btn.get_style_context()
        if is_custom:
            custom_ctx.add_class('active')
        else:
            custom_ctx.remove_class('active')
        self._custom_color_dot._dot_rgb = parse_hex_color(norm)  # type: ignore[attr-defined]
        self._custom_color_dot.queue_draw()
        self._refresh_overlay_preview()

    def _on_custom_color_clicked(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.ColorChooserDialog(
            title=tr(self._lang(), 'idle_color_dialog_title'),
            parent=self._get_parent_window(),
        )
        dialog.set_use_alpha(False)
        rgba = Gdk.RGBA()
        rgba.parse(self._draft_overlay_color)
        dialog.set_rgba(rgba)
        self._color_dialog_open = True
        try:
            if dialog.run() == Gtk.ResponseType.OK:
                chosen = dialog.get_rgba()
                hex_col = '#{:02x}{:02x}{:02x}'.format(
                    max(0, min(255, int(round(chosen.red * 255)))),
                    max(0, min(255, int(round(chosen.green * 255)))),
                    max(0, min(255, int(round(chosen.blue * 255)))),
                )
                self._select_overlay_color(hex_col)
        finally:
            dialog.destroy()
            self._color_dialog_open = False

    def _on_opacity_changed(self, scale: Gtk.Scale) -> None:
        pct = int(round(scale.get_value()))
        self.idle_opacity_val_lbl.set_text(f'{pct}%')
        self._refresh_overlay_more_summary()
        self._refresh_overlay_preview()

    def _on_overlay_size_changed(self, _scale: Gtk.Scale) -> None:
        pct = int(round(self.idle_overlay_size_scale.get_value()))
        if pct >= MAX_IDLE_OVERLAY_SIZE_PCT:
            self.idle_overlay_size_val_lbl.set_text(tr(self._lang(), 'idle_overlay_size_full'))
        else:
            self.idle_overlay_size_val_lbl.set_text(f'{pct}%')
        matched_key = next((k for k, p in OVERLAY_SIZE_PRESETS if p == pct), None)
        self._style_segmented_buttons(self._overlay_size_preset_buttons, matched_key)
        is_partial = pct < MAX_IDLE_OVERLAY_SIZE_PCT
        self.overlay_position_revealer.set_reveal_child(is_partial)
        self.overlay_pos_row.set_sensitive(is_partial)
        self.overlay_drag_hint_lbl.set_sensitive(is_partial)
        self._refresh_overlay_preview()

    def _select_overlay_position(self, pos_x: float, pos_y: float) -> None:
        self._draft_overlay_pos_x = max(0.0, min(1.0, float(pos_x)))
        self._draft_overlay_pos_y = max(0.0, min(1.0, float(pos_y)))
        self._refresh_overlay_pos_buttons()
        self._refresh_overlay_preview()

    def _on_overlay_pos_dragged(self, pos_x: float, pos_y: float) -> None:
        self._draft_overlay_pos_x = max(0.0, min(1.0, float(pos_x)))
        self._draft_overlay_pos_y = max(0.0, min(1.0, float(pos_y)))
        self._refresh_overlay_pos_buttons()

    def _refresh_overlay_pos_buttons(self) -> None:
        matched = None
        for key, px, py in OVERLAY_POSITION_PRESETS:
            if abs(self._draft_overlay_pos_x - px) <= 0.03 and abs(self._draft_overlay_pos_y - py) <= 0.03:
                matched = key
                break
        self._style_segmented_buttons(self._overlay_pos_buttons, matched)

    def _refresh_overlay_preview(self) -> None:
        opacity = max(
            MIN_IDLE_OVERLAY_OPACITY,
            min(MAX_IDLE_OVERLAY_OPACITY, self.idle_opacity_scale.get_value() / 100.0),
        )
        size_pct = max(
            MIN_IDLE_OVERLAY_SIZE_PCT,
            min(MAX_IDLE_OVERLAY_SIZE_PCT, int(round(self.idle_overlay_size_scale.get_value()))),
        )
        self.overlay_size_preview.set_preview(
            self._draft_overlay_color,
            opacity,
            size_pct,
            pos_x=self._draft_overlay_pos_x,
            pos_y=self._draft_overlay_pos_y,
        )

    def _on_preview_overlay_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_preview_idle_overlay:
            opacity = max(
                MIN_IDLE_OVERLAY_OPACITY,
                min(MAX_IDLE_OVERLAY_OPACITY, self.idle_opacity_scale.get_value() / 100.0),
            )
            size_pct = max(
                MIN_IDLE_OVERLAY_SIZE_PCT,
                min(MAX_IDLE_OVERLAY_SIZE_PCT, int(round(self.idle_overlay_size_scale.get_value()))),
            )
            self.on_preview_idle_overlay(
                self._draft_overlay_color,
                opacity,
                size_pct,
                self._draft_overlay_pos_x,
                self._draft_overlay_pos_y,
            )

    def _on_sound_preset_changed(self, combo: Gtk.ComboBoxText) -> None:
        active = combo.get_active_id()
        if active in VALID_SOUND_PRESETS:
            self._draft_sound_preset = active

    def _on_sound_volume_changed(self, scale: Gtk.Scale) -> None:
        vol = int(round(scale.get_value()))
        self.sound_volume_val_lbl.set_text(f'{vol}%')

    def _on_test_sound_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_test_sound:
            vol = max(MIN_SOUND_VOLUME, min(MAX_SOUND_VOLUME, int(round(self.sound_volume_scale.get_value()))))
            self.on_test_sound(vol, self._draft_sound_preset)

    def _on_reload_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_hide_host is not None:
            self.on_hide_host()
        if self.on_reload_app:
            self.on_reload_app()

    def _on_quit_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_hide_host is not None:
            self.on_hide_host()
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
            self._refresh_goals_ui()
            return
        age = max(0, int(time.time() - linked.fetched_at))
        if age < 60:
            self.acc_synced_lbl.set_text(tr(lang, 'synced_just_now'))
        elif age < 3600:
            self.acc_synced_lbl.set_text(tr(lang, 'synced_min_ago', mins=age // 60))
        else:
            self.acc_synced_lbl.set_text(tr(lang, 'synced_hr_ago', hours=age // 3600))
        self._refresh_goals_ui()

    def _repopulate_refresh_combo(self, lang: str, selected_id: Optional[str] = None) -> None:
        prev_id = selected_id or self.refresh_combo.get_active_id() or str(DEFAULT_REFRESH_INTERVAL)
        self.refresh_combo.remove_all()
        for sec in SYNC_INTERVAL_OPTIONS:
            self.refresh_combo.append(str(sec), tr(lang, f'sync_opt_{sec}'))
        if not self.refresh_combo.set_active_id(prev_id):
            self.refresh_combo.set_active_id(str(DEFAULT_REFRESH_INTERVAL))
        self._refresh_acc_sync_summary()

    def _repopulate_sound_combo(self, lang: str, selected_id: Optional[str] = None) -> None:
        prev_id = selected_id or self._draft_sound_preset or DEFAULT_SOUND_PRESET
        self.sound_preset_combo.remove_all()
        for preset in VALID_SOUND_PRESETS:
            self.sound_preset_combo.append(preset, tr(lang, f'sound_preset_{preset}'))
        if not self.sound_preset_combo.set_active_id(prev_id):
            self.sound_preset_combo.set_active_id(DEFAULT_SOUND_PRESET)

    def apply_language(self, lang: str) -> None:
        norm = normalize_lang(lang)
        ltr_keep = [
            self.refresh_combo,
            self.lang_seg_box,
            self.preset_row,
            self.pill_mode_row,
            self.browser_row,
            self.period_day_row1,
            self.period_day_row2,
            self.default_target_stepper,
            self.day_target_stepper,
            self.goal_days_row,
            self.almost_spin,
            self.idle_time_inputs_box,
            self.overlay_size_preview,
            self.overlay_size_seg,
            self.overlay_pos_seg,
            self.idle_overlay_size_scale,
            self.idle_color_row,
            self.idle_opacity_scale,
            self.sound_preset_combo,
            self.sound_volume_scale,
            self.author_sub_lbl,
            self.author_github_btn,
        ]
        apply_rtl_layout(self, is_rtl(norm), ltr_widgets=ltr_keep)

        self.header_title_lbl.set_text(tr(norm, 'widget_settings'))
        self.header_sub_lbl.set_text(tr(norm, f'settings_sub_{self._active_tab}'))

        for tid in ('general', 'goals', 'alerts', 'about'):
            self._tab_buttons[tid].set_label(tr(norm, f'settings_tab_{tid}'))

        # General
        self.acc_sec_title.set_text(tr(norm, 'accounts_title').upper())
        self.sync_now_btn.set_label(f"↻  {tr(norm, 'sync_now_btn')}")
        self.acc_sync_title_lbl.set_text(tr(norm, 'sign_in_auto_sync_label'))
        self.web_login_btn.set_label(tr(norm, 'web_login_btn'))
        self.refresh_int_lbl.set_text(tr(norm, 'auto_sync_every'))
        self._repopulate_refresh_combo(norm)
        self.acc_adv_title_lbl.set_text(tr(norm, 'browser_cookies_more'))
        self.acc_adv_summary_lbl.set_text('')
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
        self._style_segmented_buttons(self._lang_buttons, norm)

        self.topbar_sec_title.set_text(tr(norm, 'sec_top_bar'))
        self.topbar_mode_lbl.set_text(tr(norm, 'dock_top_bar'))
        self.pin_pos_lbl.set_text(tr(norm, 'pin_position_toggle'))
        self.show_pill_eta_lbl.set_text(tr(norm, 'show_pill_eta_short'))
        self.notif_lbl.set_text(tr(norm, 'desktop_notifications'))
        self.display_adv_title_lbl.set_text(tr(norm, 'advanced_toggle'))
        self.display_adv_summary_lbl.set_text(tr(norm, 'display_adv_summary'))
        self.bar_pos_lbl.set_text(tr(norm, 'bar_position_label'))
        self._preset_buttons['left'].set_label(tr(norm, 'preset_left'))
        self._preset_buttons['center_right'].set_label(tr(norm, 'preset_center_right'))
        self._preset_buttons['right'].set_label(tr(norm, 'preset_right'))
        self.pill_mode_lbl.set_text(tr(norm, 'pill_display_short'))
        self._mode_buttons['hms'].set_label(tr(norm, 'mode_hms'))
        self._mode_buttons['hours'].set_label(tr(norm, 'mode_hours_short'))
        self._mode_buttons['period_pct'].set_label(tr(norm, 'mode_period_pct'))
        self.goal_notify_lbl.set_text(tr(norm, 'goal_reached_notify'))
        self.almost_lbl.set_text(tr(norm, 'almost_goal_toggle'))
        self.almost_min_lbl.set_text(tr(norm, 'minutes_before_goal'))
        self.min_unit_lbl.set_text(tr(norm, 'min_short'))

        # Goals
        self.daily_target_sec_lbl.set_text(tr(norm, 'daily_target_sec'))
        self.reset_all_auto_btn.set_label(tr(norm, 'reset_to_auto'))
        self.default_target_lbl.set_text(tr(norm, 'default_target_label'))
        self.default_target_sub_lbl.set_text(tr(norm, 'default_target_applies_sub'))
        self.goals_tap_hint_lbl.set_text(tr(norm, 'goals_tap_day_hint'))
        self.day_off_lbl.set_text(tr(norm, 'day_off_skip_this'))
        self.copy_workdays_btn.set_label(tr(norm, 'copy_to_workdays'))
        self.reset_auto_btn.set_label(tr(norm, 'reset_to_auto'))
        self.off_days_sec_lbl.set_text(tr(norm, 'off_days_sec'))
        self.off_days_title_lbl.set_text(tr(norm, 'off_days_holidays_label'))
        self.weekly_off_lbl.set_text(tr(norm, 'weekly_off_days_label'))
        self.skip_off_period_lbl.set_text(tr(norm, 'skip_off_in_period_label'))
        self.skip_off_period_sub_lbl.set_text(tr(norm, 'skip_off_in_period_sub'))
        self.silence_idle_off_lbl.set_text(tr(norm, 'silence_idle_off_days_label'))
        self.one_off_dates_lbl.set_text(tr(norm, 'one_off_dates_label'))
        self.add_date_btn.set_label(tr(norm, 'add_date_btn'))
        self._refresh_goals_ui()

        # Alerts
        self.prelock_sec_lbl.set_text(tr(norm, 'pre_lock_sec'))
        self.idle_flash_lbl.set_text(tr(norm, 'flash_before_lock_label'))
        self.idle_flash_off_hint_lbl.set_text(tr(norm, 'idle_flash_off_hint'))
        self.idle_trigger_title_lbl.set_text(tr(norm, 'idle_flash_after'))
        self.idle_after_lbl.set_text(tr(norm, 'idle_flash_after'))
        self.idle_min_unit_lbl.set_text(tr(norm, 'min_unit_short'))
        self.idle_sec_unit_lbl.set_text(tr(norm, 'sec_short'))
        self._refresh_trigger_summary()
        self._refresh_idle_flash_ui(self.idle_flash_switch.get_active())

        self.overlay_sec_lbl.set_text(tr(norm, 'screen_overlay_sec'))
        self.idle_overlay_lbl.set_text(tr(norm, 'idle_overlay_short'))
        self.idle_size_lbl.set_text(tr(norm, 'overlay_size_label'))
        for key, _pct in OVERLAY_SIZE_PRESETS:
            self._overlay_size_preset_buttons[key].set_label(tr(norm, f'overlay_size_{key}'))
        self.overlay_more_title_lbl.set_text(tr(norm, 'more_options_label'))
        self.overlay_custom_lbl.set_text(tr(norm, 'overlay_custom_size_label'))
        self.overlay_drag_hint_lbl.set_text(tr(norm, 'overlay_drag_hint'))
        self.overlay_pos_lbl.set_text(tr(norm, 'overlay_position_label'))
        self._overlay_pos_buttons['center'].set_label(tr(norm, 'overlay_pos_center'))
        self.idle_color_lbl.set_text(tr(norm, 'idle_overlay_color'))
        self.idle_custom_color_lbl.set_text(tr(norm, 'idle_overlay_custom_color'))
        self.idle_opacity_lbl.set_text(tr(norm, 'idle_overlay_opacity'))
        self.idle_preview_btn.set_label(tr(norm, 'idle_overlay_preview'))
        self._refresh_overlay_more_summary()

        self.sound_sec_lbl.set_text(tr(norm, 'sound_sec'))
        self.sound_lbl.set_text(tr(norm, 'play_sound_alert_label'))
        self.sound_hint_lbl.set_text(tr(norm, 'sound_off_hint'))
        self.sound_preset_lbl.set_text(tr(norm, 'sound_preset_label'))
        self._repopulate_sound_combo(norm, self._draft_sound_preset)
        self.sound_test_btn.set_label(f"▶  {tr(norm, 'sound_test_btn')}")
        self.sound_vol_lbl.set_text(tr(norm, 'sound_volume_label'))
        self._refresh_sound_status_ui(self.sound_switch.get_active())

        # About
        self.version_sec_lbl.set_text(tr(norm, 'version_sec'))
        if self._pending_update_ver:
            self.update_status_lbl.set_text(tr(norm, 'update_available_lbl', version=self._pending_update_ver))
            self.update_btn.set_label(tr(norm, 'install_version', version=self._pending_update_ver))
        else:
            self.update_status_lbl.set_text(tr(norm, 'version_label', version=__version__))
            self.update_btn.set_label(tr(norm, 'check_updates'))
        self.creator_sec_lbl.set_text(tr(norm, 'creator_sec'))
        self.author_role_badge.set_text(tr(norm, 'author_role_badge'))
        self.author_github_lbl.set_text(tr(norm, 'github_repo_btn'))

        self.app_sec_lbl.set_text(tr(norm, 'app_sec'))
        self.about_maint_title_lbl.set_text(tr(norm, 'maintenance_label'))
        self.about_maint_summary_lbl.set_text(tr(norm, 'maintenance_summary'))
        self.guide_btn.set_label(tr(norm, 'open_guide_btn'))
        self.reset_pos_btn.set_label(tr(norm, 'reset_position'))
        self.reload_app_btn.set_label(tr(norm, 'reload_app'))
        self.quit_app_btn.set_label(tr(norm, 'quit_app'))

        self.cancel_btn.set_label(tr(norm, 'cancel'))
        self.save_btn.set_label(tr(norm, 'save'))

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

    def _collapse_all_disclosures(self) -> None:
        for btn, chev_lbl, revealer in self._disclosures:
            self._set_disclosure_open(btn, chev_lbl, revealer, False)

    def _sync_from_config(self) -> None:
        cfg = self.config_service.config
        self.top_bar_switch.set_active(cfg.top_bar_mode)
        self.pin_switch.set_active(cfg.position_locked)
        self.show_pill_eta_switch.set_active(cfg.show_pill_eta)
        self.preset_row.set_sensitive(cfg.top_bar_mode)
        self._select_pill_mode(cfg.pill_display_mode)
        self._select_browser(cfg.browser_preference)
        self._select_period_start_day(cfg.period_start_weekday)

        # Goals draft
        self._draft_manual_enabled = bool(cfg.manual_daily_target_enabled)
        self._draft_default_target_min = int(cfg.manual_daily_target_minutes)
        self.default_target_stepper.set_minutes(self._draft_default_target_min, notify=False)
        self._draft_day_targets = dict(cfg.manual_daily_targets)
        self._draft_off_weekdays = set(cfg.off_weekdays)
        self._draft_skipped_dates = list(cfg.skipped_dates)
        self.skip_off_in_period_switch.set_active(cfg.skip_off_days_in_period)
        self.silence_idle_off_days_switch.set_active(cfg.silence_idle_on_off_days)
        self._selected_goal_wd = None
        self._goals_transient_warning = ''

        # Alerts draft
        self.idle_flash_switch.set_active(cfg.idle_flash_enabled)
        clamped_idle = max(MIN_IDLE_FLASH_SECONDS, min(MAX_IDLE_FLASH_SECONDS, int(cfg.idle_flash_seconds)))
        mins, secs = divmod(clamped_idle, 60)
        self._syncing_idle_time = True
        try:
            self.idle_min_spin.set_value(mins)
            self.idle_sec_spin.get_adjustment().set_upper(0 if mins >= (MAX_IDLE_FLASH_SECONDS // 60) else 59)
            self.idle_sec_spin.set_value(secs)
        finally:
            self._syncing_idle_time = False

        self.idle_overlay_switch.set_active(cfg.idle_overlay_enabled)
        self._draft_overlay_pos_x = cfg.idle_overlay_pos_x
        self._draft_overlay_pos_y = cfg.idle_overlay_pos_y
        self._select_overlay_color(cfg.idle_overlay_color)
        pct = int(round(cfg.idle_overlay_opacity * 100))
        self.idle_opacity_scale.set_value(pct)
        self.idle_opacity_val_lbl.set_text(f'{pct}%')
        self.idle_overlay_size_scale.set_value(cfg.idle_overlay_size_pct)
        self._refresh_overlay_pos_buttons()

        self._refresh_idle_flash_ui(cfg.idle_flash_enabled)
        self.overlay_controls_revealer.set_reveal_child(cfg.idle_overlay_enabled)

        self._draft_sound_preset = cfg.sound_preset if cfg.sound_preset in VALID_SOUND_PRESETS else DEFAULT_SOUND_PRESET
        self.sound_switch.set_active(cfg.sound_enabled)
        self.sound_volume_scale.set_value(cfg.sound_volume)
        self.sound_volume_val_lbl.set_text(f'{cfg.sound_volume}%')
        self.sound_controls_revealer.set_reveal_child(cfg.sound_enabled)

        closest = min(SYNC_INTERVAL_OPTIONS, key=lambda s: abs(s - cfg.refresh_interval_seconds))
        self.apply_language(cfg.language)
        self.refresh_combo.set_active_id(str(closest))
        self._refresh_acc_sync_summary()
        self._on_overlay_size_changed(self.idle_overlay_size_scale)
        self.notif_switch.set_active(cfg.notifications_enabled)
        self.goal_notify_switch.set_active(cfg.goal_reached_notify)
        self.almost_switch.set_active(cfg.almost_goal_enabled)
        self.almost_spin.set_value(cfg.almost_goal_minutes)
        self.almost_spin.set_sensitive(cfg.almost_goal_enabled)
        self._sync_notif_sensitivity()
        self._collapse_all_disclosures()

    def _on_cancel_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_close_panel is not None:
            self.on_close_panel()

    def _on_save_clicked(self, _btn: Gtk.Button) -> None:
        cfg = self.config_service.config
        prev_top_bar_mode = cfg.top_bar_mode

        cfg.top_bar_mode = self.top_bar_switch.get_active()
        cfg.position_locked = self.pin_switch.get_active()
        cfg.show_pill_eta = self.show_pill_eta_switch.get_active()

        # Goals
        cfg.manual_daily_target_enabled = bool(self._draft_manual_enabled)
        if self._draft_manual_enabled:
            cfg.manual_daily_target_minutes = max(
                MIN_MANUAL_DAILY_TARGET_MINUTES,
                min(MAX_MANUAL_DAILY_TARGET_MINUTES, self.default_target_stepper.get_minutes()),
            )
        else:
            cfg.manual_daily_target_minutes = max(
                MIN_MANUAL_DAILY_TARGET_MINUTES,
                min(MAX_MANUAL_DAILY_TARGET_MINUTES, self._draft_default_target_min),
            )
        cfg.manual_daily_targets = {
            wd: max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, val))
            for wd, val in sorted(self._draft_day_targets.items())
            if 0 <= wd <= 6
        }
        effective_target_h = (
            float(self._linked_state.target_hours)
            if self._linked_state and self._linked_state.target_hours and self._linked_state.target_hours > 0
            else float(cfg.period_target_hours)
        )
        cfg.off_weekdays = sorted(self._draft_off_weekdays)[:max_weekly_off_days(effective_target_h)]
        cfg.skipped_dates = sorted(set(self._draft_skipped_dates))
        cfg.skip_off_days_in_period = self.skip_off_in_period_switch.get_active()
        cfg.silence_idle_on_off_days = self.silence_idle_off_days_switch.get_active()

        # Alerts
        cfg.idle_flash_enabled = self.idle_flash_switch.get_active()
        total_idle_sec = int(self.idle_min_spin.get_value()) * 60 + int(self.idle_sec_spin.get_value())
        cfg.idle_flash_seconds = max(MIN_IDLE_FLASH_SECONDS, min(MAX_IDLE_FLASH_SECONDS, total_idle_sec))
        cfg.idle_overlay_enabled = self.idle_overlay_switch.get_active()
        cfg.idle_overlay_color = normalize_hex_color(self._draft_overlay_color)
        cfg.idle_overlay_opacity = round(
            max(
                MIN_IDLE_OVERLAY_OPACITY,
                min(MAX_IDLE_OVERLAY_OPACITY, self.idle_opacity_scale.get_value() / 100.0),
            ),
            2,
        )
        cfg.idle_overlay_size_pct = max(
            MIN_IDLE_OVERLAY_SIZE_PCT,
            min(MAX_IDLE_OVERLAY_SIZE_PCT, int(round(self.idle_overlay_size_scale.get_value()))),
        )
        cfg.idle_overlay_pos_x = round(max(0.0, min(1.0, float(self._draft_overlay_pos_x))), 2)
        cfg.idle_overlay_pos_y = round(max(0.0, min(1.0, float(self._draft_overlay_pos_y))), 2)
        cfg.sound_enabled = self.sound_switch.get_active()
        cfg.sound_volume = max(
            MIN_SOUND_VOLUME,
            min(MAX_SOUND_VOLUME, int(round(self.sound_volume_scale.get_value()))),
        )
        cfg.sound_preset = self._draft_sound_preset if self._draft_sound_preset in VALID_SOUND_PRESETS else DEFAULT_SOUND_PRESET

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

        if cfg.top_bar_mode != prev_top_bar_mode and self.on_top_bar_mode_changed:
            if self.on_hide_host is not None:
                self.on_hide_host()
            self.config_service.save(notify=False)
            GLib.idle_add(self.on_top_bar_mode_changed, cfg.top_bar_mode)
        else:
            self.config_service.save(notify=True)
            self.on_sync_accounts()
            if self.on_close_panel is not None:
                self.on_close_panel()

    def _on_guide_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_hide_host is not None:
            self.on_hide_host()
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
        return (
            self._color_dialog_open
            or self._date_dialog_open
            or (bool(self._is_child_modal_open()) if self._is_child_modal_open else False)
        )

    def sync_and_reset(
        self,
        linked: Optional[LinkedAccountsState] = None,
        local: Optional[LocalTrackerSnapshot] = None,
    ) -> None:
        if linked is not None:
            self._linked_state = linked
        if local is not None:
            self._local_snapshot = local
        self._sync_from_config()
        self._refresh_goals_ui()
        self._refresh_idle_flash_ui(self.idle_flash_switch.get_active())
        self._refresh_sound_status_ui(self.sound_switch.get_active())

    def get_visible(self) -> bool:
        if self._host_visible_cb is not None:
            return self._host_visible_cb()
        return super().get_visible()

    def contains_screen_point(self, lx: int, ly: int) -> bool:
        if self._host_contains_cb is not None:
            return self._host_contains_cb(lx, ly)
        return False

    def close_window(self) -> None:
        if self._host_close_cb is not None:
            self._host_close_cb()
        elif self.on_close_panel is not None:
            self.on_close_panel()

    def open_window(
        self,
        linked: Optional[LinkedAccountsState] = None,
        local: Optional[LocalTrackerSnapshot] = None,
    ) -> None:
        if self._host_open_cb is not None:
            self._host_open_cb(linked, local)
        else:
            self.sync_and_reset(linked=linked, local=local)


SettingsWindow = SettingsPanel
