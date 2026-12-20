"""4-tab Widget Settings coordinator (General | Goals | Alerts | About)."""

from typing import Callable, Dict, List, Optional, Set, Tuple

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.i18n import normalize_lang, tr
from xattendo_widget.models import (
    LinkedAccountsState,
    LocalTrackerSnapshot,
    PeriodGoalsPlan,
)
from xattendo_widget.services.config_service import ConfigService
from xattendo_widget.services.update_service import UpdateService
from xattendo_widget.ui.settings import (
    about_tab,
    alerts_overlay,
    alerts_tab,
    chrome,
    config_sync,
    controls,
    general_accounts,
    general_display,
    goals_actions,
    goals_refresh,
    goals_tab,
    language,
)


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
        on_request_recalibration: Optional[Callable[[], None]] = None,
        on_preview_idle_overlay: Optional[
            Callable[[str, float, int, float, float], None]
        ] = None,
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
        self.on_request_recalibration = on_request_recalibration
        self.on_preview_idle_overlay = on_preview_idle_overlay
        self.on_test_sound = on_test_sound
        self.on_close_panel = on_close_panel
        self.on_hide_host = on_hide_host
        self._get_parent_window_cb = get_parent_window

        chrome.init_panel_state(self)
        chrome.build_settings_chrome(self)
        self._switch_tab("general")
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
        return controls.make_divider()

    @staticmethod
    def _show_no_show_all_box(box: Gtk.Container) -> None:
        controls.show_no_show_all_box(box)

    def _switch_tab(self, tab_id: str) -> None:
        self._active_tab = tab_id
        self.settings_stack.set_visible_child_name(tab_id)
        for tid, btn in self._tab_buttons.items():
            ctx = btn.get_style_context()
            if tid == tab_id:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        self.header_sub_lbl.set_text(tr(self._lang(), f"settings_sub_{tab_id}"))

    @staticmethod
    def _set_disclosure_open(
        btn: Gtk.Button,
        chevron_lbl: Gtk.Label,
        revealer: Gtk.Revealer,
        open_state: bool,
    ) -> None:
        controls.set_disclosure_open(btn, chevron_lbl, revealer, open_state)

    def _build_disclosure_row(
        self,
        content: Gtk.Widget,
        on_toggled: Optional[Callable[[bool], None]] = None,
    ) -> Tuple[Gtk.Box, Gtk.Button, Gtk.Label, Gtk.Label, Gtk.Label, Gtk.Revealer]:
        return controls.build_disclosure_row(
            self._disclosures, content, on_toggled=on_toggled
        )

    @staticmethod
    def _style_segmented_buttons(
        mapping: Dict[object, Gtk.Button], active_key: object
    ) -> None:
        controls.style_segmented_buttons(mapping, active_key)

    # ------------------------------------------------------------------
    # Tab 1: General (Accounts, Language, Top Bar & Display)
    # ------------------------------------------------------------------
    def _build_general_tab(self) -> Gtk.Widget:
        return general_display.build_general_tab(self)

    def _build_accounts_section(self) -> Gtk.Widget:
        return general_accounts.build_accounts_section(self)

    def _build_language_section(self) -> Gtk.Widget:
        return general_display.build_language_section(self)

    def _build_display_section(self) -> Gtk.Widget:
        return general_display.build_display_section(self)

    # ------------------------------------------------------------------
    # Tab 2: Goals (Period Target >=30h, 7 Chronological Slots, Summary, Off Days)
    # ------------------------------------------------------------------
    def _build_goals_tab(self) -> Gtk.Widget:
        return goals_tab.build_goals_tab(self)

    # ------------------------------------------------------------------
    # Tab 3: Alerts (Pre-Lock Flash, Screen Overlay, Sound)
    # ------------------------------------------------------------------
    def _build_alerts_tab(self) -> Gtk.Widget:
        return alerts_tab.build_alerts_tab(self)

    # ------------------------------------------------------------------
    # Tab 4: About (Version, Creator, App Maintenance)
    # ------------------------------------------------------------------
    def _build_about_tab(self) -> Gtk.Widget:
        return about_tab.build_about_tab(self)

    # ------------------------------------------------------------------
    # Handlers & Draft Sync
    # ------------------------------------------------------------------
    def _sync_notif_sensitivity(self) -> None:
        alerts_tab.sync_notif_sensitivity(self)

    def _refresh_acc_sync_summary(self) -> None:
        general_accounts.refresh_acc_sync_summary(self)

    def _refresh_trigger_summary(self) -> None:
        alerts_tab.refresh_trigger_summary(self)

    def _refresh_overlay_more_summary(self) -> None:
        alerts_overlay.refresh_overlay_more_summary(self)

    def _on_language_selected(self, lang_code: str) -> None:
        general_display.on_language_selected(self, lang_code)

    def _select_pill_mode(self, mode: str) -> None:
        general_display.select_pill_mode(self, mode)

    def _on_preset_clicked(self, preset: str) -> None:
        general_display.on_preset_clicked(self, preset)

    def _select_browser(self, browser: str) -> None:
        general_accounts.select_browser(self, browser)

    def _select_period_start_day(self, wd: Optional[int]) -> None:
        general_display.select_period_start_day(self, wd)

    def _on_period_target_changed(self, _spin: Gtk.SpinButton) -> None:
        goals_actions.on_period_target_changed(self, _spin)

    def _on_goal_mode_selected(self, mode: str) -> None:
        goals_actions.on_goal_mode_selected(self, mode)

    def _on_default_target_changed(self, minutes: int) -> None:
        goals_actions.on_default_target_changed(self, minutes)

    def _on_reset_all_to_auto(self, _btn: Gtk.Button) -> None:
        goals_actions.on_reset_all_to_auto(self, _btn)

    def _select_goal_slot(self, date_iso: str) -> None:
        goals_actions.select_goal_slot(self, date_iso)

    def _on_selected_day_target_changed(self, minutes: int) -> None:
        goals_actions.on_selected_day_target_changed(self, minutes)

    def _format_off_limit_message(
        self, reason: str, req_days: int, hours_val: float
    ) -> str:
        return goals_actions.format_off_limit_message(self, reason, req_days, hours_val)

    def _current_today_net_sec(self) -> float:
        return goals_actions.current_today_net_sec(self)

    def _check_can_add_off_day(
        self, add_weekday: Optional[int] = None, add_skipped_date: Optional[str] = None
    ) -> bool:
        return goals_actions.check_can_add_off_day(
            self, add_weekday=add_weekday, add_skipped_date=add_skipped_date
        )

    def _on_weekly_off_btn_clicked(self, wd: int) -> None:
        goals_actions.on_weekly_off_btn_clicked(self, wd)

    def _on_day_off_toggled(self, sw: Gtk.Switch, _param) -> None:
        goals_actions.on_day_off_toggled(self, sw, _param)

    def _on_copy_to_remaining_days(self, _btn: Gtk.Button) -> None:
        goals_actions.on_copy_to_remaining_days(self, _btn)

    def _on_reset_day_to_auto(self, _btn: Gtk.Button) -> None:
        goals_actions.on_reset_day_to_auto(self, _btn)

    def _on_add_date_clicked(self, _btn: Gtk.Button) -> None:
        goals_actions.on_add_date_clicked(self, _btn)

    def _remove_skipped_date(self, date_iso: str) -> None:
        goals_actions.remove_skipped_date(self, date_iso)

    def _compute_goals_plan(self) -> PeriodGoalsPlan:
        return goals_actions.compute_goals_plan(self)

    def _refresh_goals_ui(self) -> None:
        goals_refresh.refresh_goals_ui(self)

    def _on_idle_time_changed(self, _spin: Gtk.SpinButton) -> None:
        alerts_tab.on_idle_time_changed(self, _spin)

    def _refresh_idle_flash_ui(self, enabled: Optional[bool] = None) -> None:
        alerts_tab.refresh_idle_flash_ui(self, enabled)

    def _on_idle_flash_toggled(self, _sw, _param) -> None:
        alerts_tab.on_idle_flash_toggled(self, _sw, _param)

    def _on_sound_toggled(self, _sw, _param) -> None:
        alerts_tab.on_sound_toggled(self, _sw, _param)

    def _refresh_sound_status_ui(self, enabled: Optional[bool] = None) -> None:
        alerts_tab.refresh_sound_status_ui(self, enabled)

    @staticmethod
    def _make_color_dot(hex_color: str) -> Gtk.DrawingArea:
        return alerts_overlay.make_color_dot(hex_color)

    def _select_overlay_color(self, hex_color: str) -> None:
        alerts_overlay.select_overlay_color(self, hex_color)

    def _on_custom_color_clicked(self, _btn: Gtk.Button) -> None:
        alerts_overlay.on_custom_color_clicked(self, _btn)

    def _on_opacity_changed(self, scale: Gtk.Scale) -> None:
        alerts_overlay.on_opacity_changed(self, scale)

    def _on_overlay_size_changed(self, pct: int) -> None:
        alerts_overlay.on_overlay_size_changed(self, pct)

    def _select_overlay_position(self, px: float, py: float) -> None:
        alerts_overlay.select_overlay_position(self, px, py)

    def _on_overlay_pos_dragged(self, px: float, py: float) -> None:
        alerts_overlay.on_overlay_pos_dragged(self, px, py)

    def _refresh_overlay_pos_buttons(self) -> None:
        alerts_overlay.refresh_overlay_pos_buttons(self)

    def _refresh_overlay_preview(self) -> None:
        alerts_overlay.refresh_overlay_preview(self)

    def _on_preview_overlay_clicked(self, _btn: Gtk.Button) -> None:
        alerts_overlay.on_preview_overlay_clicked(self, _btn)

    def _on_sound_preset_changed(self, combo: Gtk.ComboBoxText) -> None:
        alerts_tab.on_sound_preset_changed(self, combo)

    def _on_sound_volume_changed(self, scale: Gtk.Scale) -> None:
        alerts_tab.on_sound_volume_changed(self, scale)

    def _on_test_sound_clicked(self, _btn: Gtk.Button) -> None:
        alerts_tab.on_test_sound_clicked(self, _btn)

    def _on_reload_clicked(self, _btn: Gtk.Button) -> None:
        about_tab.on_reload_clicked(self, _btn)

    def _on_quit_clicked(self, _btn: Gtk.Button) -> None:
        about_tab.on_quit_clicked(self, _btn)

    def update_linked_status(self, linked: Optional[LinkedAccountsState]) -> None:
        general_accounts.update_linked_status(self, linked)

    def _repopulate_refresh_combo(
        self, lang: str, selected_id: Optional[str] = None
    ) -> None:
        general_display.repopulate_refresh_combo(self, lang, selected_id)

    def _repopulate_sound_combo(
        self, lang: str, selected_id: Optional[str] = None
    ) -> None:
        alerts_tab.repopulate_sound_combo(self, lang, selected_id)

    def apply_language(self, lang: str) -> None:
        language.apply_settings_language(self, lang)

    def _on_update_clicked(self, _btn: Gtk.Button) -> None:
        about_tab.on_update_clicked(self, _btn)

    def _on_update_checked(self, ok: bool, info) -> bool:
        return about_tab.on_update_checked(self, ok, info)

    def _on_update_applied(self, ok: bool, err: str) -> bool:
        return about_tab.on_update_applied(self, ok, err)

    def _collapse_all_disclosures(self) -> None:
        for btn, chev_lbl, revealer in self._disclosures:
            self._set_disclosure_open(btn, chev_lbl, revealer, False)

    def _sync_from_config(self) -> None:
        config_sync.sync_from_config(self)

    def _on_cancel_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_close_panel is not None:
            self.on_close_panel()

    def _on_save_clicked(self, _btn: Gtk.Button) -> None:
        config_sync.on_save_clicked(self, _btn)

    def _on_guide_clicked(self, _btn: Gtk.Button) -> None:
        if self.on_hide_host is not None:
            self.on_hide_host()
        if self.on_open_guide:
            self.on_open_guide()

    def _on_web_login_clicked(self, _btn: Gtk.Button) -> None:
        general_accounts.on_web_login_clicked(self, _btn)

    def _on_clear_cookies_clicked(self, _btn: Gtk.Button) -> None:
        general_accounts.on_clear_cookies_clicked(self, _btn)

    def _on_recalibrate_clicked(self, _btn: Gtk.Button) -> None:
        general_accounts.on_recalibrate_clicked(self, _btn)

    def sync_captured_credentials(self) -> None:
        """Kept as a no-op hook for PillWindow credential capture callbacks."""

    def set_available_update(
        self, version: Optional[str], download_url: str = ""
    ) -> None:
        about_tab.set_available_update(self, version, download_url)

    @property
    def is_modal_open(self) -> bool:
        return (
            self._color_dialog_open
            or self._date_dialog_open
            or (
                bool(self._is_child_modal_open())
                if self._is_child_modal_open
                else False
            )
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
