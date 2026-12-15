"""Goals tab layout builder for SettingsPanel."""

from typing import Dict, Tuple

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.constants import (
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    DEFAULT_PERIOD_TARGET_HOURS,
    MAX_PERIOD_TARGET_HOURS,
    MIN_PERIOD_TARGET_HOURS,
)
from xattendo_widget.ui.ring_widget import GoalPlanProgressBar
from xattendo_widget.ui.settings.controls import DurationStepper, make_divider


def build_goals_tab(panel) -> Gtk.Widget:
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    page.set_border_width(14)

    # Card 1: PERIOD TARGET
    target_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
    target_card.get_style_context().add_class("xattendo-section")

    t_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.daily_target_sec_lbl = Gtk.Label(xalign=0)
    panel.daily_target_sec_lbl.get_style_context().add_class("xattendo-section-title")
    panel.attendo_min_badge = Gtk.Label()
    panel.attendo_min_badge.get_style_context().add_class("xattendo-attendo-min-pill")
    t_hdr.pack_start(panel.daily_target_sec_lbl, True, True, 0)
    t_hdr.pack_end(panel.attendo_min_badge, False, False, 0)
    target_card.pack_start(t_hdr, False, False, 0)

    # Period target row (>= 30h hard floor)
    pt_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    pt_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    panel.period_target_lbl = Gtk.Label(xalign=0)
    panel.period_target_lbl.get_style_context().add_class("xattendo-field-label")
    panel.period_target_sub_lbl = Gtk.Label(xalign=0)
    panel.period_target_sub_lbl.get_style_context().add_class("xattendo-hint")
    pt_col.pack_start(panel.period_target_lbl, False, False, 0)
    pt_col.pack_start(panel.period_target_sub_lbl, False, False, 0)
    pt_row.pack_start(pt_col, True, True, 0)

    pt_right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    panel.period_target_stepper = DurationStepper(
        initial_minutes=int(round(DEFAULT_PERIOD_TARGET_HOURS * 60)),
        step_minutes=60,
        min_minutes=int(round(MIN_PERIOD_TARGET_HOURS * 60)),
        max_minutes=int(round(MAX_PERIOD_TARGET_HOURS * 60)),
        format_mode="hm_colon",
        on_changed=panel._on_period_target_changed,
    )
    panel.period_target_stepper.val_lbl.set_width_chars(6)
    hm_hint_pt = Gtk.Label(label="h:m")
    hm_hint_pt.get_style_context().add_class("xattendo-hint")
    pt_right.pack_start(panel.period_target_stepper, False, False, 0)
    pt_right.pack_start(hm_hint_pt, False, False, 0)
    pt_row.pack_end(pt_right, False, False, 0)
    target_card.pack_start(pt_row, False, False, 0)

    # Mode row: Auto-balance | Fixed daily
    mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.goals_mode_lbl = Gtk.Label(xalign=0)
    panel.goals_mode_lbl.get_style_context().add_class("xattendo-field-label")
    mode_row.pack_start(panel.goals_mode_lbl, True, True, 0)

    panel.goals_mode_seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    panel.goals_mode_seg.set_homogeneous(True)
    panel.goals_mode_seg.get_style_context().add_class("xattendo-segmented")
    for mode_key in ("auto", "fixed"):
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-seg-btn")
        btn.connect("clicked", lambda _b, mk=mode_key: panel._on_goal_mode_selected(mk))
        panel.goals_mode_seg.pack_start(btn, True, True, 0)
        panel._goal_mode_buttons[mode_key] = btn
    mode_row.pack_end(panel.goals_mode_seg, False, False, 0)
    target_card.pack_start(mode_row, False, False, 0)

    # Fixed daily target row (only revealed in Fixed mode)
    def_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    def_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    panel.default_target_lbl = Gtk.Label(xalign=0)
    panel.default_target_lbl.get_style_context().add_class("xattendo-field-label")
    panel.default_target_sub_lbl = Gtk.Label(xalign=0)
    panel.default_target_sub_lbl.get_style_context().add_class("xattendo-hint")
    def_col.pack_start(panel.default_target_lbl, False, False, 0)
    def_col.pack_start(panel.default_target_sub_lbl, False, False, 0)
    def_row.pack_start(def_col, True, True, 0)

    def_right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    panel.default_target_stepper = DurationStepper(
        initial_minutes=DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
        step_minutes=15,
        on_changed=panel._on_default_target_changed,
    )
    hm_hint1 = Gtk.Label(label="h:m")
    hm_hint1.get_style_context().add_class("xattendo-hint")
    def_right.pack_start(panel.default_target_stepper, False, False, 0)
    def_right.pack_start(hm_hint1, False, False, 0)
    def_row.pack_end(def_right, False, False, 0)

    panel.fixed_target_revealer = Gtk.Revealer()
    panel.fixed_target_revealer.set_transition_type(
        Gtk.RevealerTransitionType.SLIDE_DOWN
    )
    panel.fixed_target_revealer.set_transition_duration(150)
    panel.fixed_target_revealer.set_reveal_child(False)
    panel.fixed_target_revealer.add(def_row)
    target_card.pack_start(panel.fixed_target_revealer, False, False, 0)
    page.pack_start(target_card, False, False, 0)

    # Card 2: PERIOD · START – END (7 Chronological Slots + Bonus Bar + Day Editor)
    period_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
    period_card.get_style_context().add_class("xattendo-section")

    p_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.period_range_sec_lbl = Gtk.Label(xalign=0)
    panel.period_range_sec_lbl.get_style_context().add_class("xattendo-section-title")
    panel.reset_all_auto_btn = Gtk.Button()
    panel.reset_all_auto_btn.get_style_context().add_class("xattendo-flat-link")
    panel.reset_all_auto_btn.set_no_show_all(True)
    panel.reset_all_auto_btn.connect("clicked", panel._on_reset_all_to_auto)
    panel.period_counted_tag_lbl = Gtk.Label(xalign=1)
    panel.period_counted_tag_lbl.get_style_context().add_class("xattendo-hint")
    p_hdr.pack_start(panel.period_range_sec_lbl, True, True, 0)
    p_hdr.pack_end(panel.period_counted_tag_lbl, False, False, 0)
    p_hdr.pack_end(panel.reset_all_auto_btn, False, False, 4)
    period_card.pack_start(p_hdr, False, False, 0)

    # 7 Chronological 4-line Period Day Tiles (Slot 0..6)
    panel.goal_days_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    panel.goal_days_row.set_homogeneous(True)
    for idx in range(7):
        tile_btn = Gtk.Button()
        tile_btn.get_style_context().add_class("xattendo-day-tile")
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_halign(Gtk.Align.CENTER)
        wd_lbl = Gtk.Label()
        wd_lbl.get_style_context().add_class("xattendo-day-tile-wd")
        num_lbl = Gtk.Label()
        num_lbl.set_direction(Gtk.TextDirection.LTR)
        num_lbl.get_style_context().add_class("xattendo-day-tile-num")
        val_lbl = Gtk.Label(label="4h 00")
        val_lbl.set_direction(Gtk.TextDirection.LTR)
        val_lbl.get_style_context().add_class("xattendo-day-tile-val")
        tag_lbl = Gtk.Label(label="auto")
        tag_lbl.get_style_context().add_class("xattendo-day-tile-tag")
        col.pack_start(wd_lbl, False, False, 0)
        col.pack_start(num_lbl, False, False, 0)
        col.pack_start(val_lbl, False, False, 0)
        col.pack_start(tag_lbl, False, False, 0)
        tile_btn.add(col)
        tile_btn.connect(
            "clicked", lambda _b, s_idx=idx: panel._select_goal_slot(s_idx)
        )
        panel.goal_days_row.pack_start(tile_btn, True, True, 0)
        panel._goal_slot_tiles.append((tile_btn, wd_lbl, val_lbl, tag_lbl, num_lbl))
    period_card.pack_start(panel.goal_days_row, False, False, 1)

    # Dynamic hint line below tiles
    panel.goals_tap_hint_lbl = Gtk.Label(xalign=0)
    panel.goals_tap_hint_lbl.set_line_wrap(True)
    panel.goals_tap_hint_lbl.set_max_width_chars(48)
    panel.goals_tap_hint_lbl.get_style_context().add_class("xattendo-hint")
    period_card.pack_start(panel.goals_tap_hint_lbl, False, False, 0)

    # Bonus ("not counted") bar — shown only when uncounted days have logged hours
    panel.goals_bonus_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    panel.goals_bonus_box.get_style_context().add_class("xattendo-bonus-bar")
    panel.goals_bonus_box.set_no_show_all(True)
    panel.goals_bonus_title_lbl = Gtk.Label(xalign=0)
    panel.goals_bonus_title_lbl.get_style_context().add_class("xattendo-field-label")
    panel.goals_bonus_pills_box = Gtk.Box(
        orientation=Gtk.Orientation.HORIZONTAL, spacing=4
    )
    panel.goals_bonus_adds_lbl = Gtk.Label(xalign=1)
    panel.goals_bonus_adds_lbl.get_style_context().add_class("xattendo-hint")
    panel.goals_bonus_box.pack_start(panel.goals_bonus_title_lbl, False, False, 0)
    panel.goals_bonus_box.pack_start(panel.goals_bonus_pills_box, True, True, 2)
    panel.goals_bonus_box.pack_end(panel.goals_bonus_adds_lbl, False, False, 0)
    period_card.pack_start(panel.goals_bonus_box, False, False, 0)

    # Selected-day editor inset box inside Revealer
    panel.day_editor_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    panel.day_editor_card.get_style_context().add_class("xattendo-day-editor-card")

    panel.day_editor_readonly_lbl = Gtk.Label(xalign=0)
    panel.day_editor_readonly_lbl.set_line_wrap(True)
    panel.day_editor_readonly_lbl.set_max_width_chars(46)
    panel.day_editor_readonly_lbl.set_no_show_all(True)
    panel.day_editor_readonly_lbl.get_style_context().add_class("xattendo-hint")
    panel.day_editor_card.pack_start(panel.day_editor_readonly_lbl, False, False, 0)

    panel.day_editor_controls_box = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL, spacing=8
    )
    panel.day_editor_controls_box.set_no_show_all(True)

    day_t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    day_t_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    panel.selected_day_target_lbl = Gtk.Label(xalign=0)
    panel.selected_day_target_lbl.get_style_context().add_class("xattendo-field-label")
    panel.selected_day_sub_lbl = Gtk.Label(xalign=0)
    panel.selected_day_sub_lbl.get_style_context().add_class("xattendo-hint")
    day_t_col.pack_start(panel.selected_day_target_lbl, False, False, 0)
    day_t_col.pack_start(panel.selected_day_sub_lbl, False, False, 0)
    day_t_row.pack_start(day_t_col, True, True, 0)

    day_t_right = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    panel.day_target_stepper = DurationStepper(
        initial_minutes=DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
        step_minutes=15,
        on_changed=panel._on_selected_day_target_changed,
    )
    hm_hint2 = Gtk.Label(label="h:m")
    hm_hint2.get_style_context().add_class("xattendo-hint")
    day_t_right.pack_start(panel.day_target_stepper, False, False, 0)
    day_t_right.pack_start(hm_hint2, False, False, 0)
    day_t_row.pack_end(day_t_right, False, False, 0)
    panel.day_editor_controls_box.pack_start(day_t_row, False, False, 0)

    day_off_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.day_off_lbl = Gtk.Label(xalign=0)
    panel.day_off_lbl.get_style_context().add_class("xattendo-field-label")
    panel.day_off_switch = Gtk.Switch()
    panel.day_off_switch.connect("notify::active", panel._on_day_off_toggled)
    day_off_row.pack_start(panel.day_off_lbl, True, True, 0)
    day_off_row.pack_end(panel.day_off_switch, False, False, 0)
    panel.day_editor_controls_box.pack_start(day_off_row, False, False, 0)

    panel.day_rebalance_banner = Gtk.Label(xalign=0)
    panel.day_rebalance_banner.set_line_wrap(True)
    panel.day_rebalance_banner.set_max_width_chars(46)
    panel.day_rebalance_banner.set_no_show_all(True)
    panel.day_rebalance_banner.get_style_context().add_class(
        "xattendo-rebalance-banner"
    )
    panel.day_editor_controls_box.pack_start(
        panel.day_rebalance_banner, False, False, 0
    )

    day_links_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.reset_auto_btn = Gtk.Button()
    panel.reset_auto_btn.get_style_context().add_class("xattendo-flat-link")
    panel.reset_auto_btn.connect("clicked", panel._on_reset_day_to_auto)
    panel.copy_workdays_btn = Gtk.Button()
    panel.copy_workdays_btn.get_style_context().add_class("xattendo-flat-link")
    panel.copy_workdays_btn.set_no_show_all(True)
    panel.copy_workdays_btn.connect("clicked", panel._on_copy_to_remaining_days)
    panel.past_days_locked_lbl = Gtk.Label(xalign=1)
    panel.past_days_locked_lbl.get_style_context().add_class("xattendo-hint")
    day_links_row.pack_start(panel.reset_auto_btn, False, False, 0)
    day_links_row.pack_start(panel.copy_workdays_btn, False, False, 4)
    day_links_row.pack_end(panel.past_days_locked_lbl, False, False, 0)
    panel.day_editor_controls_box.pack_start(day_links_row, False, False, 0)

    panel.day_editor_card.pack_start(panel.day_editor_controls_box, False, False, 0)

    panel.day_editor_revealer = Gtk.Revealer()
    panel.day_editor_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
    panel.day_editor_revealer.set_transition_duration(160)
    panel.day_editor_revealer.set_reveal_child(False)
    panel.day_editor_revealer.add(panel.day_editor_card)
    period_card.pack_start(panel.day_editor_revealer, False, False, 0)
    page.pack_start(period_card, False, False, 0)

    # Card 3: PERIOD SUMMARY
    panel.goals_summary_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
    panel.goals_summary_box.get_style_context().add_class("xattendo-section")

    s_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.period_summary_sec_lbl = Gtk.Label(xalign=0)
    panel.period_summary_sec_lbl.get_style_context().add_class("xattendo-section-title")
    panel.goals_status_pill = Gtk.Label()
    panel.goals_status_pill.get_style_context().add_class("xattendo-summary-pill")
    s_hdr.pack_start(panel.period_summary_sec_lbl, True, True, 0)
    s_hdr.pack_end(panel.goals_status_pill, False, False, 0)
    panel.goals_summary_box.pack_start(s_hdr, False, False, 0)

    # 4-Column Metric Tiles: Target | Achieved | Remaining | Counted days
    panel.goals_metrics_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    panel.goals_metrics_row.set_homogeneous(True)
    metric_specs = (
        ("target", False),
        ("achieved", True),
        ("remaining", False),
        ("counted", False),
    )
    panel._summary_metric_lbls: Dict[str, Tuple[Gtk.Label, Gtk.Label]] = {}
    for m_key, is_accent in metric_specs:
        m_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        m_card.get_style_context().add_class("xattendo-summary-metric")
        m_lbl = Gtk.Label(xalign=0)
        m_lbl.get_style_context().add_class("xattendo-summary-metric-lbl")
        m_val = Gtk.Label(label="—", xalign=0)
        m_val.set_direction(Gtk.TextDirection.LTR)
        m_val.get_style_context().add_class("xattendo-summary-metric-val")
        if is_accent:
            m_val.get_style_context().add_class("accent")
        m_card.pack_start(m_lbl, False, False, 0)
        m_card.pack_start(m_val, False, False, 0)
        panel.goals_metrics_row.pack_start(m_card, True, True, 0)
        panel._summary_metric_lbls[m_key] = (m_lbl, m_val)
    panel.goals_summary_box.pack_start(panel.goals_metrics_row, False, False, 0)

    panel.goals_plan_bar = GoalPlanProgressBar()
    panel.goals_summary_box.pack_start(panel.goals_plan_bar, False, False, 0)

    cap_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.goals_plan_caption_lbl = Gtk.Label(xalign=0)
    panel.goals_plan_caption_lbl.get_style_context().add_class("xattendo-hint")
    panel.goals_planned_total_lbl = Gtk.Label(xalign=1)
    panel.goals_planned_total_lbl.set_direction(Gtk.TextDirection.LTR)
    panel.goals_planned_total_lbl.get_style_context().add_class("xattendo-planned-val")
    cap_row.pack_start(panel.goals_plan_caption_lbl, True, True, 0)
    cap_row.pack_end(panel.goals_planned_total_lbl, False, False, 0)
    panel.goals_summary_box.pack_start(cap_row, False, False, 0)
    page.pack_start(panel.goals_summary_box, False, False, 0)

    # Blocking Error Alert Card (shown below Period Summary when plan is invalid)
    panel.goals_error_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.goals_error_box.get_style_context().add_class("xattendo-goals-error-card")
    panel.goals_error_box.set_no_show_all(True)
    panel.goals_error_lbl = Gtk.Label(xalign=0)
    panel.goals_error_lbl.set_line_wrap(True)
    panel.goals_error_lbl.set_max_width_chars(48)
    panel.goals_error_box.pack_start(panel.goals_error_lbl, True, True, 0)
    page.pack_start(panel.goals_error_box, False, False, 0)

    # Card 4: OFF DAYS
    off_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
    off_card.get_style_context().add_class("xattendo-section")

    panel.off_days_sec_lbl = Gtk.Label(xalign=0)
    panel.off_days_sec_lbl.get_style_context().add_class("xattendo-section-title")
    off_card.pack_start(panel.off_days_sec_lbl, False, False, 0)

    off_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)

    wk_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    wk_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    panel.weekly_off_lbl = Gtk.Label(xalign=0)
    panel.weekly_off_lbl.get_style_context().add_class("xattendo-field-label")
    panel.weekly_off_sub_lbl = Gtk.Label(xalign=0)
    panel.weekly_off_sub_lbl.get_style_context().add_class("xattendo-hint")
    wk_col.pack_start(panel.weekly_off_lbl, False, False, 0)
    wk_col.pack_start(panel.weekly_off_sub_lbl, False, False, 0)
    wk_hdr.pack_start(wk_col, True, True, 0)

    panel.weekly_off_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    for wd in range(7):
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-offday-btn")
        btn.connect("clicked", lambda _b, w=wd: panel._on_weekly_off_btn_clicked(w))
        panel.weekly_off_row.pack_start(btn, False, False, 0)
        panel._weekly_off_buttons[wd] = btn
    wk_hdr.pack_end(panel.weekly_off_row, False, False, 0)
    off_body.pack_start(wk_hdr, False, False, 0)

    one_off_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    panel.one_off_dates_lbl = Gtk.Label(xalign=0)
    panel.one_off_dates_lbl.get_style_context().add_class("xattendo-hint")
    one_off_row.pack_start(panel.one_off_dates_lbl, False, False, 0)

    panel.one_off_chips_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
    one_off_row.pack_start(panel.one_off_chips_box, True, True, 2)

    panel.add_date_btn = Gtk.Button()
    panel.add_date_btn.get_style_context().add_class("xattendo-date-add-btn")
    panel.add_date_btn.connect("clicked", panel._on_add_date_clicked)
    one_off_row.pack_end(panel.add_date_btn, False, False, 0)
    off_body.pack_start(one_off_row, False, False, 0)

    sil_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.silence_idle_off_lbl = Gtk.Label(xalign=0)
    panel.silence_idle_off_lbl.get_style_context().add_class("xattendo-field-label")
    panel.silence_idle_off_days_switch = Gtk.Switch()
    sil_row.pack_start(panel.silence_idle_off_lbl, True, True, 0)
    sil_row.pack_end(panel.silence_idle_off_days_switch, False, False, 0)
    off_body.pack_start(sil_row, False, False, 0)

    (
        off_days_wrap,
        panel.off_days_btn,
        panel.off_days_title_lbl,
        panel.off_days_summary_lbl,
        panel.off_days_chev_lbl,
        panel.off_days_revealer,
    ) = panel._build_disclosure_row(off_body)
    off_card.pack_start(off_days_wrap, False, False, 0)

    panel.goals_limit_lbl = Gtk.Label(xalign=0)
    panel.goals_limit_lbl.set_line_wrap(True)
    panel.goals_limit_lbl.set_max_width_chars(46)
    panel.goals_limit_lbl.set_no_show_all(True)
    panel.goals_limit_lbl.get_style_context().add_class("xattendo-goals-warn-card")
    off_card.pack_start(panel.goals_limit_lbl, False, False, 0)

    page.pack_start(off_card, False, False, 0)
    return page
