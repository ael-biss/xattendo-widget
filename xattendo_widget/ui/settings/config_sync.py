"""Config load/save synchronization for SettingsPanel."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from xattendo_widget.constants import (
    DEFAULT_IDLE_FLASH_SECONDS,
    DEFAULT_IDLE_OVERLAY_OPACITY,
    DEFAULT_IDLE_OVERLAY_POS_X,
    DEFAULT_IDLE_OVERLAY_POS_Y,
    DEFAULT_IDLE_OVERLAY_SIZE_PCT,
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_PERIOD_TARGET_HOURS,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_SOUND_PRESET,
    DEFAULT_SOUND_VOLUME,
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
    VALID_SOUND_PRESETS,
)
from xattendo_widget.core.calculator import max_weekly_off_days
from xattendo_widget.models import normalize_hex_color
from xattendo_widget.ui.settings.general_display import SYNC_INTERVAL_OPTIONS


def sync_from_config(panel) -> None:
    cfg = panel.config_service.config
    panel.top_bar_switch.set_active(cfg.top_bar_mode)
    panel.pin_switch.set_active(cfg.position_locked)
    panel.show_pill_eta_switch.set_active(cfg.show_pill_eta)
    panel.show_locked_time_switch.set_active(cfg.show_locked_time)
    panel.preset_row.set_sensitive(cfg.top_bar_mode)
    panel._select_pill_mode(cfg.pill_display_mode)
    panel._select_browser(cfg.browser_preference)
    panel._select_period_start_day(cfg.period_start_weekday)

    # Goals draft
    panel._draft_period_target_hours = max(
        MIN_PERIOD_TARGET_HOURS,
        min(
            MAX_PERIOD_TARGET_HOURS,
            float(cfg.period_target_hours or DEFAULT_PERIOD_TARGET_HOURS),
        ),
    )
    panel._draft_manual_enabled = bool(cfg.manual_daily_target_enabled)
    panel._draft_default_target_min = int(cfg.manual_daily_target_minutes)
    panel.default_target_stepper.set_minutes(
        panel._draft_default_target_min, notify=False
    )
    panel._draft_date_targets = dict(cfg.date_daily_targets)
    panel._draft_day_targets = dict(cfg.manual_daily_targets)
    panel._draft_off_weekdays = set(cfg.off_weekdays)
    panel._draft_skipped_dates = list(cfg.skipped_dates)
    panel._draft_unskipped_dates = list(cfg.unskipped_dates)
    panel.silence_idle_off_days_switch.set_active(cfg.silence_idle_on_off_days)
    panel._selected_goal_date = None
    panel._goals_transient_warning = ""

    # Alerts draft
    panel.idle_flash_switch.set_active(cfg.idle_flash_enabled)
    clamped_idle = max(
        MIN_IDLE_FLASH_SECONDS, min(MAX_IDLE_FLASH_SECONDS, int(cfg.idle_flash_seconds))
    )
    mins, secs = divmod(clamped_idle, 60)
    panel._syncing_idle_time = True
    try:
        panel.idle_min_spin.set_value(mins)
        panel.idle_sec_spin.get_adjustment().set_upper(
            0 if mins >= (MAX_IDLE_FLASH_SECONDS // 60) else 59
        )
        panel.idle_sec_spin.set_value(secs)
    finally:
        panel._syncing_idle_time = False

    panel.idle_overlay_switch.set_active(cfg.idle_overlay_enabled)
    panel._draft_overlay_pos_x = cfg.idle_overlay_pos_x
    panel._draft_overlay_pos_y = cfg.idle_overlay_pos_y
    panel._select_overlay_color(cfg.idle_overlay_color)
    pct = int(round(cfg.idle_overlay_opacity * 100))
    panel.idle_opacity_scale.set_value(pct)
    panel.idle_opacity_val_lbl.set_text(f"{pct}%")
    panel.idle_overlay_size_scale.set_value(cfg.idle_overlay_size_pct)
    panel._refresh_overlay_pos_buttons()

    panel._refresh_idle_flash_ui(cfg.idle_flash_enabled)
    panel.overlay_controls_revealer.set_reveal_child(cfg.idle_overlay_enabled)

    panel._draft_sound_preset = (
        cfg.sound_preset
        if cfg.sound_preset in VALID_SOUND_PRESETS
        else DEFAULT_SOUND_PRESET
    )
    panel.sound_switch.set_active(cfg.sound_enabled)
    panel.sound_volume_scale.set_value(cfg.sound_volume)
    panel.sound_volume_val_lbl.set_text(f"{cfg.sound_volume}%")
    panel.sound_controls_revealer.set_reveal_child(cfg.sound_enabled)

    closest = min(
        SYNC_INTERVAL_OPTIONS, key=lambda s: abs(s - cfg.refresh_interval_seconds)
    )
    panel.apply_language(cfg.language)
    panel.refresh_combo.set_active_id(str(closest))
    panel._refresh_acc_sync_summary()
    panel._on_overlay_size_changed(panel.idle_overlay_size_scale)
    panel.notif_switch.set_active(cfg.notifications_enabled)
    panel.goal_notify_switch.set_active(cfg.goal_reached_notify)
    panel.almost_switch.set_active(cfg.almost_goal_enabled)
    panel.almost_spin.set_value(cfg.almost_goal_minutes)
    panel.almost_spin.set_sensitive(cfg.almost_goal_enabled)
    panel._sync_notif_sensitivity()
    panel._collapse_all_disclosures()


def on_save_clicked(panel, _btn: Gtk.Button) -> None:
    plan = panel._compute_goals_plan()
    if not plan.is_valid:
        panel._refresh_goals_ui()
        return

    cfg = panel.config_service.config
    prev_top_bar_mode = cfg.top_bar_mode

    cfg.top_bar_mode = panel.top_bar_switch.get_active()
    cfg.position_locked = panel.pin_switch.get_active()
    cfg.show_pill_eta = panel.show_pill_eta_switch.get_active()
    cfg.show_locked_time = panel.show_locked_time_switch.get_active()

    # Goals
    cfg.period_target_hours = max(
        plan.attendo_min_hours,
        min(MAX_PERIOD_TARGET_HOURS, float(panel._draft_period_target_hours)),
    )
    cfg.manual_daily_target_enabled = bool(panel._draft_manual_enabled)
    cfg.manual_daily_target_minutes = max(
        MIN_MANUAL_DAILY_TARGET_MINUTES,
        min(MAX_MANUAL_DAILY_TARGET_MINUTES, panel._draft_default_target_min),
    )
    first_slot_date = plan.slots[0].date if plan.slots else ""
    cfg.date_daily_targets = {
        d_iso: max(
            MIN_MANUAL_DAILY_TARGET_MINUTES, min(MAX_MANUAL_DAILY_TARGET_MINUTES, val)
        )
        for d_iso, val in sorted(panel._draft_date_targets.items())
        if not first_slot_date or d_iso >= first_slot_date
    }
    cfg.manual_daily_targets = {}
    cfg.off_weekdays = sorted(panel._draft_off_weekdays)[
        : max_weekly_off_days(cfg.period_target_hours)
    ]
    cfg.skipped_dates = sorted(set(panel._draft_skipped_dates))
    cfg.unskipped_dates = sorted(set(panel._draft_unskipped_dates))
    cfg.skip_off_days_in_period = True
    cfg.silence_idle_on_off_days = panel.silence_idle_off_days_switch.get_active()

    # Alerts
    cfg.idle_flash_enabled = panel.idle_flash_switch.get_active()
    total_idle_sec = int(panel.idle_min_spin.get_value()) * 60 + int(
        panel.idle_sec_spin.get_value()
    )
    cfg.idle_flash_seconds = max(
        MIN_IDLE_FLASH_SECONDS, min(MAX_IDLE_FLASH_SECONDS, total_idle_sec)
    )
    cfg.idle_overlay_enabled = panel.idle_overlay_switch.get_active()
    cfg.idle_overlay_color = normalize_hex_color(panel._draft_overlay_color)
    cfg.idle_overlay_opacity = round(
        max(
            MIN_IDLE_OVERLAY_OPACITY,
            min(MAX_IDLE_OVERLAY_OPACITY, panel.idle_opacity_scale.get_value() / 100.0),
        ),
        2,
    )
    cfg.idle_overlay_size_pct = max(
        MIN_IDLE_OVERLAY_SIZE_PCT,
        min(
            MAX_IDLE_OVERLAY_SIZE_PCT,
            int(round(panel.idle_overlay_size_scale.get_value())),
        ),
    )
    cfg.idle_overlay_pos_x = round(
        max(0.0, min(1.0, float(panel._draft_overlay_pos_x))), 2
    )
    cfg.idle_overlay_pos_y = round(
        max(0.0, min(1.0, float(panel._draft_overlay_pos_y))), 2
    )
    cfg.sound_enabled = panel.sound_switch.get_active()
    cfg.sound_volume = max(
        MIN_SOUND_VOLUME,
        min(MAX_SOUND_VOLUME, int(round(panel.sound_volume_scale.get_value()))),
    )
    cfg.sound_preset = (
        panel._draft_sound_preset
        if panel._draft_sound_preset in VALID_SOUND_PRESETS
        else DEFAULT_SOUND_PRESET
    )

    cfg.pill_display_mode = panel._draft_mode
    cfg.browser_preference = panel._draft_browser
    cfg.period_start_weekday = panel._draft_period_start_weekday
    try:
        cfg.refresh_interval_seconds = int(
            panel.refresh_combo.get_active_id() or DEFAULT_REFRESH_INTERVAL
        )
    except ValueError:
        cfg.refresh_interval_seconds = DEFAULT_REFRESH_INTERVAL
    cfg.notifications_enabled = panel.notif_switch.get_active()
    cfg.goal_reached_notify = panel.goal_notify_switch.get_active()
    cfg.almost_goal_enabled = panel.almost_switch.get_active()
    cfg.almost_goal_minutes = int(panel.almost_spin.get_value())

    if cfg.top_bar_mode != prev_top_bar_mode and panel.on_top_bar_mode_changed:
        if panel.on_hide_host is not None:
            panel.on_hide_host()
        panel.config_service.save(notify=False)
        GLib.idle_add(panel.on_top_bar_mode_changed, cfg.top_bar_mode)
    else:
        panel.config_service.save(notify=True)
        panel.on_sync_accounts()
        if panel.on_close_panel is not None:
            panel.on_close_panel()
