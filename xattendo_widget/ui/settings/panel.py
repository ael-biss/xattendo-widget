"""4-tab Widget Settings window (General | Goals | Alerts | About) with progressive disclosure."""

import datetime
import math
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
    DEFAULT_PERIOD_TARGET_HOURS,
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
    MAX_PERIOD_TARGET_HOURS,
    MAX_SOUND_VOLUME,
    MIN_IDLE_FLASH_SECONDS,
    MIN_IDLE_OVERLAY_OPACITY,
    MIN_IDLE_OVERLAY_SIZE_PCT,
    MIN_MANUAL_DAILY_TARGET_MINUTES,
    MIN_PERIOD_TARGET_HOURS,
    MIN_SOUND_VOLUME,
    OVERLAY_POSITION_PRESETS,
    OVERLAY_SIZE_PRESETS,
    VALID_SOUND_PRESETS,
)
from xattendo_widget.core.calculator import (
    campus_today,
    can_add_off_day,
    compute_effective_today_metrics,
    compute_period_goals_plan,
    format_compact_hours,
    max_weekly_off_days,
)
from xattendo_widget.i18n import is_rtl, normalize_lang, tr
from xattendo_widget.models import (
    LinkedAccountsState,
    LocalTrackerSnapshot,
    PeriodDaySlot,
    PeriodGoalsPlan,
    VALID_BROWSERS,
    VALID_PILL_MODES,
    normalize_hex_color,
    parse_hex_color,
)
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.update_service import UpdateService
from xattendo_widget.ui.ring_widget import CircularAvatar, GoalPlanProgressBar, HeaderIcon, OverlaySizePreview
from xattendo_widget.ui.settings.about_tab import (
    build_about_tab,
    on_quit_clicked,
    on_reload_clicked,
    on_update_applied,
    on_update_checked,
    on_update_clicked,
    set_available_update,
)
from xattendo_widget.ui.settings.general_accounts import (
    build_accounts_section,
    on_clear_cookies_clicked,
    on_web_login_clicked,
    refresh_acc_sync_summary,
    select_browser,
    update_linked_status,
)
from xattendo_widget.ui.settings.general_display import (
    build_display_section,
    build_general_tab,
    build_language_section,
    on_language_selected,
    on_preset_clicked,
    repopulate_refresh_combo,
    select_period_start_day,
    select_pill_mode,
)
from xattendo_widget.ui.settings.alerts_overlay import (
    make_color_dot,
    on_custom_color_clicked,
    on_opacity_changed,
    on_overlay_pos_dragged,
    on_overlay_size_changed,
    on_preview_overlay_clicked,
    refresh_overlay_more_summary,
    refresh_overlay_pos_buttons,
    refresh_overlay_preview,
    select_overlay_color,
    select_overlay_position,
)
from xattendo_widget.ui.settings.alerts_tab import (
    build_alerts_tab,
    on_idle_flash_toggled,
    on_idle_time_changed,
    on_sound_preset_changed,
    on_sound_toggled,
    on_sound_volume_changed,
    on_test_sound_clicked,
    refresh_idle_flash_ui,
    refresh_sound_status_ui,
    refresh_trigger_summary,
    repopulate_sound_combo,
    sync_notif_sensitivity,
)
from xattendo_widget.ui.settings.goals_actions import (
    check_can_add_off_day,
    compute_goals_plan,
    current_today_net_sec,
    format_off_limit_message,
    on_add_date_clicked,
    on_copy_to_remaining_days,
    on_day_off_toggled,
    on_default_target_changed,
    on_goal_mode_selected,
    on_period_target_changed,
    on_reset_all_to_auto,
    on_reset_day_to_auto,
    on_selected_day_target_changed,
    on_weekly_off_btn_clicked,
    remove_skipped_date,
    select_goal_slot,
)
from xattendo_widget.ui.settings.goals_refresh import refresh_goals_ui
from xattendo_widget.ui.settings.goals_tab import build_goals_tab
from xattendo_widget.ui.settings.controls import (
    DurationStepper,
    _format_hm_colon,
    _format_hm_padded,
    _format_hours_compact_min,
    _format_tile_hm,
    build_disclosure_row,
    make_divider,
    set_disclosure_open,
    show_no_show_all_box,
    style_segmented_buttons,
)
from xattendo_widget.ui.styles import apply_rtl_layout

SYNC_INTERVAL_OPTIONS = (30, 60, 120, 300, 600)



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
        self._goal_slot_tiles: List[Tuple[Gtk.Button, Gtk.Label, Gtk.Label, Gtk.Label, Gtk.Label]] = []
        self._goal_mode_buttons: Dict[str, Gtk.Button] = {}
        self._weekly_off_buttons: Dict[int, Gtk.Button] = {}
        self._overlay_size_preset_buttons: Dict[str, Gtk.Button] = {}
        self._overlay_pos_buttons: Dict[str, Gtk.Button] = {}
        self._overlay_color_buttons: Dict[str, Gtk.Button] = {}
        self._disclosures: List[Tuple[Gtk.Button, Gtk.Label, Gtk.Revealer]] = []

        self._draft_mode: str = 'hms'
        self._draft_browser: str = 'auto'
        self._draft_period_start_weekday: Optional[int] = None
        self._draft_period_target_hours: float = DEFAULT_PERIOD_TARGET_HOURS
        self._draft_manual_enabled: bool = False
        self._draft_default_target_min: int = DEFAULT_MANUAL_DAILY_TARGET_MINUTES
        self._draft_date_targets: Dict[str, int] = {}
        self._draft_day_targets: Dict[int, int] = {}
        self._draft_off_weekdays: Set[int] = set()
        self._draft_skipped_dates: List[str] = []
        self._draft_unskipped_dates: List[str] = []
        self._selected_goal_date: Optional[str] = None
        self._current_goal_slots: List[PeriodDaySlot] = []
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
        scrolled.set_max_content_height(460)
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
        return make_divider()

    @staticmethod
    def _show_no_show_all_box(box: Gtk.Container) -> None:
        show_no_show_all_box(box)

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
    def _set_disclosure_open(btn: Gtk.Button, chevron_lbl: Gtk.Label, revealer: Gtk.Revealer, open_state: bool) -> None:
        set_disclosure_open(btn, chevron_lbl, revealer, open_state)

    def _build_disclosure_row(
        self,
        content: Gtk.Widget,
        on_toggled: Optional[Callable[[bool], None]] = None,
    ) -> Tuple[Gtk.Box, Gtk.Button, Gtk.Label, Gtk.Label, Gtk.Label, Gtk.Revealer]:
        return build_disclosure_row(self._disclosures, content, on_toggled=on_toggled)

    @staticmethod
    def _style_segmented_buttons(mapping: Dict[object, Gtk.Button], active_key: object) -> None:
        style_segmented_buttons(mapping, active_key)

    # ------------------------------------------------------------------
    # Tab 1: General (Accounts, Language, Top Bar & Display)
    # ------------------------------------------------------------------
    def _build_general_tab(self) -> Gtk.Widget:
        return build_general_tab(self)

    def _build_accounts_section(self) -> Gtk.Widget:
        return build_accounts_section(self)

    def _build_language_section(self) -> Gtk.Widget:
        return build_language_section(self)

    def _build_display_section(self) -> Gtk.Widget:
        return build_display_section(self)

    # ------------------------------------------------------------------
    # Tab 2: Goals (Period Target >=30h, 7 Chronological Slots, Summary, Off Days)
    # ------------------------------------------------------------------
    def _build_goals_tab(self) -> Gtk.Widget:
        return build_goals_tab(self)

    # ------------------------------------------------------------------
    # Tab 3: Alerts (Pre-Lock Flash, Screen Overlay, Sound)
    # ------------------------------------------------------------------
    def _build_alerts_tab(self) -> Gtk.Widget:
        return build_alerts_tab(self)

    # ------------------------------------------------------------------
    # Tab 4: About (Version, Creator, App Maintenance)
    # ------------------------------------------------------------------
    def _build_about_tab(self) -> Gtk.Widget:
        return build_about_tab(self)

    # ------------------------------------------------------------------
    # Handlers & Draft Sync
    # ------------------------------------------------------------------
    def _sync_notif_sensitivity(self) -> None:
        sync_notif_sensitivity(self)

    def _refresh_acc_sync_summary(self) -> None:
        refresh_acc_sync_summary(self)

    def _refresh_trigger_summary(self) -> None:
        refresh_trigger_summary(self)

    def _refresh_overlay_more_summary(self) -> None:
        refresh_overlay_more_summary(self)

    def _on_language_selected(self, lang_code: str) -> None:
        on_language_selected(self, lang_code)

    def _select_pill_mode(self, mode: str) -> None:
        select_pill_mode(self, mode)

    def _on_preset_clicked(self, preset: str) -> None:
        on_preset_clicked(self, preset)

    def _select_browser(self, browser: str) -> None:
        select_browser(self, browser)

    def _select_period_start_day(self, wd: Optional[int]) -> None:
        select_period_start_day(self, wd)

    def _on_period_target_changed(self, _spin: Gtk.SpinButton) -> None:
        on_period_target_changed(self, _spin)

    def _on_goal_mode_selected(self, mode: str) -> None:
        on_goal_mode_selected(self, mode)

    def _on_default_target_changed(self, minutes: int) -> None:
        on_default_target_changed(self, minutes)

    def _on_reset_all_to_auto(self, _btn: Gtk.Button) -> None:
        on_reset_all_to_auto(self, _btn)

    def _select_goal_slot(self, date_iso: str) -> None:
        select_goal_slot(self, date_iso)

    def _on_selected_day_target_changed(self, minutes: int) -> None:
        on_selected_day_target_changed(self, minutes)

    def _format_off_limit_message(self, reason: str, req_days: int, hours_val: float) -> str:
        return format_off_limit_message(self, reason, req_days, hours_val)

    def _current_today_net_sec(self) -> float:
        return current_today_net_sec(self)

    def _check_can_add_off_day(self, add_weekday: Optional[int] = None, add_skipped_date: Optional[str] = None) -> bool:
        return check_can_add_off_day(self, add_weekday=add_weekday, add_skipped_date=add_skipped_date)

    def _on_weekly_off_btn_clicked(self, wd: int) -> None:
        on_weekly_off_btn_clicked(self, wd)

    def _on_day_off_toggled(self, sw: Gtk.Switch, _param) -> None:
        on_day_off_toggled(self, sw, _param)

    def _on_copy_to_remaining_days(self, _btn: Gtk.Button) -> None:
        on_copy_to_remaining_days(self, _btn)

    def _on_reset_day_to_auto(self, _btn: Gtk.Button) -> None:
        on_reset_day_to_auto(self, _btn)

    def _on_add_date_clicked(self, _btn: Gtk.Button) -> None:
        on_add_date_clicked(self, _btn)

    def _remove_skipped_date(self, date_iso: str) -> None:
        remove_skipped_date(self, date_iso)

    def _compute_goals_plan(self) -> PeriodGoalsPlan:
        return compute_goals_plan(self)

    def _refresh_goals_ui(self) -> None:
        refresh_goals_ui(self)

    def _on_idle_time_changed(self) -> None:
        on_idle_time_changed(self)

    def _refresh_idle_flash_ui(self, enabled: Optional[bool] = None) -> None:
        refresh_idle_flash_ui(self, enabled)

    def _on_idle_flash_toggled(self, _sw, _param) -> None:
        on_idle_flash_toggled(self, _sw, _param)

    def _on_sound_toggled(self, _sw, _param) -> None:
        on_sound_toggled(self, _sw, _param)

    def _refresh_sound_status_ui(self, enabled: Optional[bool] = None) -> None:
        refresh_sound_status_ui(self, enabled)

    @staticmethod
    def _make_color_dot(self, hex_color: Optional[str]) -> Gtk.DrawingArea:
        return make_color_dot(hex_color)

    def _select_overlay_color(self, hex_color: str) -> None:
        select_overlay_color(self, hex_color)

    def _on_custom_color_clicked(self, _btn: Gtk.Button) -> None:
        on_custom_color_clicked(self, _btn)

    def _on_opacity_changed(self, scale: Gtk.Scale) -> None:
        on_opacity_changed(self, scale)

    def _on_overlay_size_changed(self, pct: int) -> None:
        on_overlay_size_changed(self, pct)

    def _select_overlay_position(self, px: float, py: float) -> None:
        select_overlay_position(self, px, py)

    def _on_overlay_pos_dragged(self, px: float, py: float) -> None:
        on_overlay_pos_dragged(self, px, py)

    def _refresh_overlay_pos_buttons(self) -> None:
        refresh_overlay_pos_buttons(self)

    def _refresh_overlay_preview(self) -> None:
        refresh_overlay_preview(self)

    def _on_preview_overlay_clicked(self, _btn: Gtk.Button) -> None:
        on_preview_overlay_clicked(self, _btn)

    def _on_sound_preset_changed(self, combo: Gtk.ComboBoxText) -> None:
        on_sound_preset_changed(self, combo)

    def _on_sound_volume_changed(self, scale: Gtk.Scale) -> None:
        on_sound_volume_changed(self, scale)

    def _on_test_sound_clicked(self, _btn: Gtk.Button) -> None:
        on_test_sound_clicked(self, _btn)

    def _on_reload_clicked(self, _btn: Gtk.Button) -> None:
        on_reload_clicked(self, _btn)

    def _on_quit_clicked(self, _btn: Gtk.Button) -> None:
        on_quit_clicked(self, _btn)

    def update_linked_status(self, linked: Optional[LinkedAccountsState]) -> None:
        update_linked_status(self, linked)

    def _repopulate_refresh_combo(self, lang: str, selected_id: Optional[str] = None) -> None:
        repopulate_refresh_combo(self, lang, selected_id)

    def _repopulate_sound_combo(self, lang: str, selected_id: Optional[str] = None) -> None:
        repopulate_sound_combo(self, lang, selected_id)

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
            self.period_target_stepper,
            self.goals_mode_seg,
            self.default_target_stepper,
            self.day_target_stepper,
            self.goal_days_row,
            self.goals_bonus_pills_box,
            self.goals_metrics_row,
            self.goals_plan_bar,
            self.weekly_off_row,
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
        self.daily_target_sec_lbl.set_text(tr(norm, 'period_target_card_sec'))
        self.reset_all_auto_btn.set_label(tr(norm, 'reset_to_auto'))
        self.period_target_lbl.set_text(tr(norm, 'period_target_field_label'))
        self.goals_mode_lbl.set_text(tr(norm, 'mode_label'))
        self._goal_mode_buttons['auto'].set_label(tr(norm, 'goals_mode_auto_balance'))
        self._goal_mode_buttons['fixed'].set_label(tr(norm, 'goals_mode_fixed_daily'))
        self.default_target_lbl.set_text(tr(norm, 'fixed_daily_target_label'))
        self.default_target_sub_lbl.set_text(tr(norm, 'fixed_daily_same_sub'))
        self.goals_bonus_title_lbl.set_text(tr(norm, 'bonus_not_counted_title'))
        self.goals_bonus_adds_lbl.set_text(tr(norm, 'bonus_adds_to_achieved'))
        self.day_off_lbl.set_text(tr(norm, 'day_off_skip_date_label'))
        self.copy_workdays_btn.set_label(tr(norm, 'apply_to_remaining_days'))
        self.reset_auto_btn.set_label(tr(norm, 'unpin_back_to_auto'))
        self.past_days_locked_lbl.set_text(tr(norm, 'past_days_locked_note'))
        self.period_summary_sec_lbl.set_text(tr(norm, 'period_summary_sec'))
        self._summary_metric_lbls['target'][0].set_text(tr(norm, 'metric_target'))
        self._summary_metric_lbls['achieved'][0].set_text(tr(norm, 'metric_achieved'))
        self._summary_metric_lbls['remaining'][0].set_text(tr(norm, 'metric_remaining'))
        self._summary_metric_lbls['counted'][0].set_text(tr(norm, 'metric_counted_days'))
        self.goals_plan_caption_lbl.set_text(tr(norm, 'achieved_plus_planned_caption'))
        self.off_days_sec_lbl.set_text(tr(norm, 'off_days_sec'))
        self.off_days_title_lbl.set_text(tr(norm, 'weekly_off_and_oneoff_label'))
        self.weekly_off_lbl.set_text(tr(norm, 'recurring_weekly_off_label'))
        self.weekly_off_sub_lbl.set_text(tr(norm, 'recurring_weekly_off_sub'))
        for wd in range(7):
            self._weekly_off_buttons[wd].set_label(tr(norm, f'wd_short_{wd}'))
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
        on_update_clicked(self, _btn)

    def _on_update_checked(self, ok: bool, info) -> bool:
        return on_update_checked(self, ok, info)

    def _on_update_applied(self, ok: bool, err: str) -> bool:
        return on_update_applied(self, ok, err)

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
        self._draft_period_target_hours = max(
            MIN_PERIOD_TARGET_HOURS,
            min(MAX_PERIOD_TARGET_HOURS, float(cfg.period_target_hours or DEFAULT_PERIOD_TARGET_HOURS)),
        )
        self._draft_manual_enabled = bool(cfg.manual_daily_target_enabled)
        self._draft_default_target_min = int(cfg.manual_daily_target_minutes)
        self.default_target_stepper.set_minutes(self._draft_default_target_min, notify=False)
        self._draft_date_targets = dict(cfg.date_daily_targets)
        self._draft_day_targets = dict(cfg.manual_daily_targets)
        self._draft_off_weekdays = set(cfg.off_weekdays)
        self._draft_skipped_dates = list(cfg.skipped_dates)
        self._draft_unskipped_dates = list(cfg.unskipped_dates)
        self.silence_idle_off_days_switch.set_active(cfg.silence_idle_on_off_days)
        self._selected_goal_date = None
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
        plan = self._compute_goals_plan()
        if not plan.is_valid:
            self._refresh_goals_ui()
            return

        cfg = self.config_service.config
        prev_top_bar_mode = cfg.top_bar_mode

        cfg.top_bar_mode = self.top_bar_switch.get_active()
        cfg.position_locked = self.pin_switch.get_active()
        cfg.show_pill_eta = self.show_pill_eta_switch.get_active()

        # Goals
        cfg.period_target_hours = max(
            plan.attendo_min_hours,
            min(MAX_PERIOD_TARGET_HOURS, float(self._draft_period_target_hours)),
        )
        cfg.manual_daily_target_enabled = bool(self._draft_manual_enabled)
        cfg.manual_daily_target_minutes = max(
            MIN_MANUAL_DAILY_TARGET_MINUTES,
            min(MAX_MANUAL_DAILY_TARGET_MINUTES, self._draft_default_target_min),
        )
        first_slot_date = plan.slots[0].date if plan.slots else ''
        cfg.date_daily_targets = {
            d_iso: max(MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, val))
            for d_iso, val in sorted(self._draft_date_targets.items())
            if not first_slot_date or d_iso >= first_slot_date
        }
        cfg.manual_daily_targets = {}
        cfg.off_weekdays = sorted(self._draft_off_weekdays)[:max_weekly_off_days(cfg.period_target_hours)]
        cfg.skipped_dates = sorted(set(self._draft_skipped_dates))
        cfg.unskipped_dates = sorted(set(self._draft_unskipped_dates))
        cfg.skip_off_days_in_period = True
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
        on_web_login_clicked(self, _btn)

    def _on_clear_cookies_clicked(self, _btn: Gtk.Button) -> None:
        on_clear_cookies_clicked(self, _btn)

    def sync_captured_credentials(self) -> None:
        """Kept as a no-op hook for PillWindow credential capture callbacks."""

    def set_available_update(self, version: Optional[str], download_url: str = '') -> None:
        set_available_update(self, version, download_url)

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
