"""Localization refresh helpers for all SettingsPanel tabs."""

from xattendo_widget import __version__
from xattendo_widget.constants import OVERLAY_SIZE_PRESETS
from xattendo_widget.core.calculator import max_weekly_off_days
from xattendo_widget.i18n import is_rtl, normalize_lang, tr
from xattendo_widget.models import VALID_BROWSERS
from xattendo_widget.ui.styles import apply_rtl_layout


def apply_settings_language(panel, lang: str) -> None:
    norm = normalize_lang(lang)
    ltr_keep = [
        panel.refresh_combo,
        panel.lang_seg_box,
        panel.preset_row,
        panel.pill_mode_row,
        panel.browser_row,
        panel.period_day_row1,
        panel.period_day_row2,
        panel.period_target_stepper,
        panel.goals_mode_seg,
        panel.default_target_stepper,
        panel.day_target_stepper,
        panel.goal_days_row,
        panel.goals_bonus_pills_box,
        panel.goals_metrics_row,
        panel.goals_plan_bar,
        panel.weekly_off_row,
        panel.almost_spin,
        panel.idle_time_inputs_box,
        panel.overlay_size_preview,
        panel.overlay_size_seg,
        panel.overlay_pos_seg,
        panel.idle_overlay_size_scale,
        panel.idle_color_row,
        panel.idle_opacity_scale,
        panel.sound_preset_combo,
        panel.sound_volume_scale,
        panel.author_sub_lbl,
        panel.author_github_btn,
    ]
    apply_rtl_layout(panel, is_rtl(norm), ltr_widgets=ltr_keep)

    panel.header_title_lbl.set_text(tr(norm, "widget_settings"))
    panel.header_sub_lbl.set_text(tr(norm, f"settings_sub_{panel._active_tab}"))
    if hasattr(panel, "back_icon_btn"):
        panel.back_icon_btn.set_tooltip_text(tr(norm, "back_to_overview"))

    for tid in ("general", "goals", "alerts", "about"):
        panel._tab_buttons[tid].set_label(tr(norm, f"settings_tab_{tid}"))

    # General
    panel.acc_sec_title.set_text(tr(norm, "accounts_title").upper())
    panel.sync_now_btn.set_label(f"↻  {tr(norm, 'sync_now_btn')}")
    panel.acc_sync_title_lbl.set_text(tr(norm, "sign_in_auto_sync_label"))
    panel.web_login_btn.set_label(tr(norm, "web_login_btn"))
    panel.recalibrate_btn.set_label(tr(norm, "recalibrate_today_btn"))
    panel.refresh_int_lbl.set_text(tr(norm, "auto_sync_every"))
    panel._repopulate_refresh_combo(norm)
    panel.acc_adv_title_lbl.set_text(tr(norm, "browser_cookies_more"))
    panel.acc_adv_summary_lbl.set_text("")
    panel.browser_lbl.set_text(tr(norm, "browser_pref_label"))
    for b in VALID_BROWSERS:
        panel._browser_buttons[b].set_label(tr(norm, f"browser_{b}"))
    panel.period_start_day_lbl.set_text(tr(norm, "period_start_day_label"))
    panel._period_day_buttons[None].set_label(tr(norm, "period_start_auto"))
    for wd in range(7):
        panel._period_day_buttons[wd].set_label(tr(norm, f"wd_short_{wd}"))
    panel.relink_btn.set_label(tr(norm, "relink_accounts_btn"))
    panel.clear_cookies_btn.set_label(tr(norm, "clear_cookies_btn"))
    panel.update_linked_status(panel._linked_state)

    panel.lang_sec_title.set_text(tr(norm, "sec_language"))
    panel.lang_field_lbl.set_text(tr(norm, "language_label"))
    panel._style_segmented_buttons(panel._lang_buttons, norm)

    panel.topbar_sec_title.set_text(tr(norm, "sec_top_bar"))
    panel.topbar_mode_lbl.set_text(tr(norm, "dock_top_bar"))
    panel.pin_pos_lbl.set_text(tr(norm, "pin_position_toggle"))
    panel.show_pill_eta_lbl.set_text(tr(norm, "show_pill_eta_short"))
    panel.show_locked_time_lbl.set_text(tr(norm, "show_locked_time_label"))
    panel.notif_lbl.set_text(tr(norm, "desktop_notifications"))
    panel.display_adv_title_lbl.set_text(tr(norm, "advanced_toggle"))
    panel.display_adv_summary_lbl.set_text(tr(norm, "display_adv_summary"))
    panel.bar_pos_lbl.set_text(tr(norm, "bar_position_label"))
    panel._preset_buttons["left"].set_label(tr(norm, "preset_left"))
    panel._preset_buttons["center_right"].set_label(tr(norm, "preset_center_right"))
    panel._preset_buttons["right"].set_label(tr(norm, "preset_right"))
    panel.pill_mode_lbl.set_text(tr(norm, "pill_display_short"))
    panel._mode_buttons["hms"].set_label(tr(norm, "mode_hms"))
    panel._mode_buttons["hours"].set_label(tr(norm, "mode_hours_short"))
    panel._mode_buttons["period_pct"].set_label(tr(norm, "mode_period_pct"))
    panel.goal_notify_lbl.set_text(tr(norm, "goal_reached_notify"))
    panel.almost_lbl.set_text(tr(norm, "almost_goal_toggle"))
    panel.almost_min_lbl.set_text(tr(norm, "minutes_before_goal"))
    panel.min_unit_lbl.set_text(tr(norm, "min_short"))

    # Goals
    panel.daily_target_sec_lbl.set_text(tr(norm, "period_target_card_sec"))
    panel.reset_all_auto_btn.set_label(tr(norm, "reset_to_auto"))
    panel.period_target_lbl.set_text(tr(norm, "period_target_field_label"))
    panel.goals_mode_lbl.set_text(tr(norm, "mode_label"))
    panel._goal_mode_buttons["auto"].set_label(tr(norm, "goals_mode_auto_balance"))
    panel._goal_mode_buttons["fixed"].set_label(tr(norm, "goals_mode_fixed_daily"))
    panel.default_target_lbl.set_text(tr(norm, "fixed_daily_target_label"))
    panel.default_target_sub_lbl.set_text(tr(norm, "fixed_daily_same_sub"))
    panel.goals_bonus_title_lbl.set_text(tr(norm, "bonus_not_counted_title"))
    panel.goals_bonus_adds_lbl.set_text(tr(norm, "bonus_adds_to_achieved"))
    panel.day_off_lbl.set_text(tr(norm, "day_off_skip_date_label"))
    panel.copy_workdays_btn.set_label(tr(norm, "apply_to_remaining_days"))
    panel.reset_auto_btn.set_label(tr(norm, "unpin_back_to_auto"))
    panel.past_days_locked_lbl.set_text(tr(norm, "past_days_locked_note"))
    panel.period_summary_sec_lbl.set_text(tr(norm, "period_summary_sec"))
    panel._summary_metric_lbls["target"][0].set_text(tr(norm, "metric_target"))
    panel._summary_metric_lbls["achieved"][0].set_text(tr(norm, "metric_achieved"))
    panel._summary_metric_lbls["remaining"][0].set_text(tr(norm, "metric_remaining"))
    panel._summary_metric_lbls["counted"][0].set_text(tr(norm, "metric_counted_days"))
    panel.goals_plan_caption_lbl.set_text(tr(norm, "achieved_plus_planned_caption"))
    panel.off_days_sec_lbl.set_text(tr(norm, "off_days_sec"))
    panel.off_days_title_lbl.set_text(tr(norm, "weekly_off_and_oneoff_label"))
    panel.weekly_off_lbl.set_text(tr(norm, "recurring_weekly_off_label"))
    panel.weekly_off_sub_lbl.set_text(tr(norm, "recurring_weekly_off_sub"))
    for wd in range(7):
        panel._weekly_off_buttons[wd].set_label(tr(norm, f"wd_short_{wd}"))
    panel.silence_idle_off_lbl.set_text(tr(norm, "silence_idle_off_days_label"))
    panel.one_off_dates_lbl.set_text(tr(norm, "one_off_dates_label"))
    panel.add_date_btn.set_label(tr(norm, "add_date_btn"))
    panel._refresh_goals_ui()

    # Alerts
    panel.prelock_sec_lbl.set_text(tr(norm, "pre_lock_sec"))
    panel.idle_flash_lbl.set_text(tr(norm, "flash_before_lock_label"))
    panel.idle_flash_off_hint_lbl.set_text(tr(norm, "idle_flash_off_hint"))
    panel.idle_trigger_title_lbl.set_text(tr(norm, "idle_flash_after"))
    panel.idle_after_lbl.set_text(tr(norm, "idle_flash_after"))
    panel.idle_min_unit_lbl.set_text(tr(norm, "min_unit_short"))
    panel.idle_sec_unit_lbl.set_text(tr(norm, "sec_short"))
    panel._refresh_trigger_summary()
    panel._refresh_idle_flash_ui(panel.idle_flash_switch.get_active())

    panel.overlay_sec_lbl.set_text(tr(norm, "screen_overlay_sec"))
    panel.idle_overlay_lbl.set_text(tr(norm, "idle_overlay_short"))
    panel.idle_size_lbl.set_text(tr(norm, "overlay_size_label"))
    for key, _pct in OVERLAY_SIZE_PRESETS:
        panel._overlay_size_preset_buttons[key].set_label(
            tr(norm, f"overlay_size_{key}")
        )
    panel.overlay_more_title_lbl.set_text(tr(norm, "more_options_label"))
    panel.overlay_custom_lbl.set_text(tr(norm, "overlay_custom_size_label"))
    panel.overlay_drag_hint_lbl.set_text(tr(norm, "overlay_drag_hint"))
    panel.overlay_pos_lbl.set_text(tr(norm, "overlay_position_label"))
    panel._overlay_pos_buttons["center"].set_label(tr(norm, "overlay_pos_center"))
    panel.idle_color_lbl.set_text(tr(norm, "idle_overlay_color"))
    panel.idle_custom_color_lbl.set_text(tr(norm, "idle_overlay_custom_color"))
    panel.idle_opacity_lbl.set_text(tr(norm, "idle_overlay_opacity"))
    panel.idle_preview_btn.set_label(tr(norm, "idle_overlay_preview"))
    panel._refresh_overlay_more_summary()

    panel.sound_sec_lbl.set_text(tr(norm, "sound_sec"))
    panel.sound_lbl.set_text(tr(norm, "play_sound_alert_label"))
    panel.sound_hint_lbl.set_text(tr(norm, "sound_off_hint"))
    panel.sound_preset_lbl.set_text(tr(norm, "sound_preset_label"))
    panel._repopulate_sound_combo(norm, panel._draft_sound_preset)
    panel.sound_test_btn.set_label(f"▶  {tr(norm, 'sound_test_btn')}")
    panel.sound_vol_lbl.set_text(tr(norm, "sound_volume_label"))
    panel._refresh_sound_status_ui(panel.sound_switch.get_active())

    # About
    panel.version_sec_lbl.set_text(tr(norm, "version_sec"))
    if panel._pending_update_ver:
        panel.update_status_lbl.set_text(
            tr(norm, "update_available_lbl", version=panel._pending_update_ver)
        )
        panel.update_btn.set_label(
            tr(norm, "install_version", version=panel._pending_update_ver)
        )
    else:
        panel.update_status_lbl.set_text(tr(norm, "version_label", version=__version__))
        panel.update_btn.set_label(tr(norm, "check_updates"))
    panel.creator_sec_lbl.set_text(tr(norm, "creator_sec"))
    panel.author_role_badge.set_text(tr(norm, "author_role_badge"))
    panel.author_github_lbl.set_text(tr(norm, "github_repo_btn"))

    panel.app_sec_lbl.set_text(tr(norm, "app_sec"))
    panel.about_maint_title_lbl.set_text(tr(norm, "maintenance_label"))
    panel.about_maint_summary_lbl.set_text(tr(norm, "maintenance_summary"))
    panel.guide_btn.set_label(tr(norm, "open_guide_btn"))
    panel.reset_pos_btn.set_label(tr(norm, "reset_position"))
    panel.reload_app_btn.set_label(tr(norm, "reload_app"))
    panel.quit_app_btn.set_label(tr(norm, "quit_app"))

    panel.cancel_btn.set_label(tr(norm, "cancel"))
    panel.save_btn.set_label(tr(norm, "save"))
