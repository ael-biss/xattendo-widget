"""Goals tab UI refresh helpers for SettingsPanel."""

import datetime
import math
from typing import Dict, Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.constants import (
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    MAX_PERIOD_TARGET_HOURS,
    MIN_PERIOD_TARGET_HOURS,
)
from xattendo_widget.core.calculator import format_compact_hours, max_weekly_off_days
from xattendo_widget.i18n import tr
from xattendo_widget.models import PeriodDaySlot, PeriodGoalsPlan
from xattendo_widget.ui.settings.controls import (
    _format_hm_colon,
    _format_hm_padded,
    _format_hours_compact_min,
    _format_tile_hm,
)


def refresh_goals_ui(panel) -> None:
    lang = panel._lang()
    plan = panel._compute_goals_plan()
    panel._current_goal_slots = list(plan.slots)

    # Card 1: Period target stepper (>= Attendo min 30h)
    min_pt_min = int(round(plan.attendo_min_hours * 60))
    max_pt_min = int(round(MAX_PERIOD_TARGET_HOURS * 60))
    panel.period_target_stepper.set_bounds(min_pt_min, max_pt_min)
    eff_pt_min = int(round(plan.target_hours * 60))
    panel.period_target_stepper.set_minutes(eff_pt_min, notify=False)
    panel._draft_period_target_hours = plan.target_hours

    min_h_str = format_compact_hours(plan.attendo_min_hours * 3600.0)
    panel.attendo_min_badge.set_text(tr(lang, "attendo_min_pill_fmt", min_h=min_h_str))
    panel.period_target_sub_lbl.set_text(
        tr(lang, "period_target_hard_min_sub_fmt", min_h=min_h_str)
    )

    # Mode segmented & Fixed revealer
    panel._style_segmented_buttons(
        panel._goal_mode_buttons, "fixed" if panel._draft_manual_enabled else "auto"
    )
    panel.fixed_target_revealer.set_reveal_child(panel._draft_manual_enabled)
    panel.default_target_stepper.set_minutes(
        panel._draft_default_target_min, notify=False
    )

    # Card 2: PERIOD · START – END
    if plan.slots:
        try:
            s_dt = datetime.date.fromisoformat(plan.slots[0].date)
            e_dt = datetime.date.fromisoformat(plan.slots[-1].date)
            s_str = s_dt.strftime("%b %-d").upper()
            e_str = e_dt.strftime("%b %-d").upper()
        except ValueError:
            s_str, e_str = plan.slots[0].date, plan.slots[-1].date
        panel.period_range_sec_lbl.set_text(
            tr(lang, "period_range_sec_fmt", start=s_str, end=e_str)
        )
    else:
        panel.period_range_sec_lbl.set_text(
            tr(lang, "period_range_sec_fmt", start="—", end="—")
        )
    panel.period_counted_tag_lbl.set_text(tr(lang, "seven_counted_days_lbl"))

    if (
        panel._draft_manual_enabled
        or panel._draft_date_targets
        or panel._draft_day_targets
    ):
        panel.reset_all_auto_btn.show()
    else:
        panel.reset_all_auto_btn.hide()

    # 7 Chronological 4-line Period Day Tiles
    for idx, (btn, wd_lbl, val_lbl, tag_lbl, num_lbl) in enumerate(
        panel._goal_slot_tiles
    ):
        ctx = btn.get_style_context()
        for cls in ("selected", "off", "done", "today", "pinned"):
            ctx.remove_class(cls)
        if idx >= len(plan.slots):
            btn.hide()
            continue
        btn.show()
        slot = plan.slots[idx]
        wd_lbl.set_text(tr(lang, f"wd_short_{slot.weekday}"))
        try:
            dt = datetime.date.fromisoformat(slot.date)
            num_lbl.set_text(str(dt.day))
        except ValueError:
            num_lbl.set_text("")

        if slot.status == "past_done":
            ctx.add_class("done")
            val_lbl.set_text(_format_tile_hm(int(round(slot.logged_hours * 60.0))))
            tag_lbl.set_text(tr(lang, "day_tile_done_check"))
            btn.set_tooltip_text(tr(lang, "day_tile_tip_past_done"))
        elif slot.is_off:
            ctx.add_class("off")
            val_lbl.set_text(tr(lang, "day_tile_off"))
            tag_lbl.set_text(
                tr(lang, "day_tile_today_lower") if slot.status == "today" else ""
            )
            btn.set_tooltip_text(tr(lang, "day_tile_tip_off"))
        else:
            eff_min = max(0, int(round(slot.target_hours * 60.0)))
            val_lbl.set_text(_format_tile_hm(eff_min))
            if slot.is_custom:
                ctx.add_class("pinned")
                tag_lbl.set_text(tr(lang, "day_tile_pinned_lower"))
                btn.set_tooltip_text(tr(lang, "day_tile_tip_pinned"))
            elif slot.status == "today":
                ctx.add_class("today")
                tag_lbl.set_text(tr(lang, "day_tile_today_lower"))
                btn.set_tooltip_text(
                    tr(
                        lang,
                        (
                            "day_tile_tip_manual_default"
                            if panel._draft_manual_enabled
                            else "day_tile_tip_auto"
                        ),
                    )
                )
            elif panel._draft_manual_enabled:
                tag_lbl.set_text(tr(lang, "day_tile_fixed_lower"))
                btn.set_tooltip_text(tr(lang, "day_tile_tip_manual_default"))
            else:
                tag_lbl.set_text(tr(lang, "day_tile_auto_lower"))
                btn.set_tooltip_text(tr(lang, "day_tile_tip_auto"))

        if (
            panel._selected_goal_date is not None
            and slot.date == panel._selected_goal_date
        ):
            ctx.add_class("selected")

    # Dynamic hint line below tiles
    off_slots = [s for s in plan.slots if s.is_off]
    if off_slots:
        off_names = ", ".join(tr(lang, f"wd_short_{s.weekday}") for s in off_slots)
        panel.goals_tap_hint_lbl.set_text(
            tr(lang, "goals_hint_off_fmt", days=off_names, count=plan.working_days)
        )
    elif panel._draft_manual_enabled:
        panel.goals_tap_hint_lbl.set_text(tr(lang, "goals_hint_fixed"))
    else:
        panel.goals_tap_hint_lbl.set_text(tr(lang, "goals_hint_default"))

    # Bonus ("not counted") bar
    for child in panel.goals_bonus_pills_box.get_children():
        panel.goals_bonus_pills_box.remove(child)
    if plan.bonus_days:
        for b in plan.bonus_days:
            try:
                dt = datetime.date.fromisoformat(b.date)
                d_lbl = dt.strftime("%b %-d")
            except ValueError:
                d_lbl = b.date
            pill = Gtk.Label(
                label=f"{d_lbl} · {format_compact_hours(b.hours * 3600.0)}"
            )
            pill.set_direction(Gtk.TextDirection.LTR)
            pill.get_style_context().add_class("xattendo-bonus-pill")
            panel.goals_bonus_pills_box.pack_start(pill, False, False, 0)
        panel._show_no_show_all_box(panel.goals_bonus_box)
    else:
        panel.goals_bonus_box.hide()

    # Selected-day editor
    selected_slot = next(
        (s for s in plan.slots if s.date == panel._selected_goal_date), None
    )
    can_off = False
    off_reason = ""
    off_min_days = 0
    off_hrs = 0.0
    ed_ctx = panel.day_editor_card.get_style_context()
    ed_ctx.remove_class("pinned")

    if selected_slot is None:
        panel._selected_goal_date = None
        panel.day_editor_revealer.set_reveal_child(False)
    else:
        panel.day_editor_revealer.set_reveal_child(True)
        try:
            sel_dt = datetime.date.fromisoformat(selected_slot.date)
            day_label = f"{tr(lang, f'wd_short_{selected_slot.weekday}')}, {sel_dt.strftime('%b %-d')}"
        except ValueError:
            day_label = tr(lang, f"wd_full_{selected_slot.weekday}")

        if not selected_slot.is_editable:
            panel.day_editor_controls_box.hide()
            panel.day_editor_readonly_lbl.set_text(
                tr(
                    lang,
                    "day_past_locked_fmt",
                    day=day_label,
                    logged=format_compact_hours(selected_slot.logged_hours * 3600.0),
                )
            )
            panel.day_editor_readonly_lbl.show()
        else:
            if selected_slot.is_custom:
                ed_ctx.add_class("pinned")
            panel.day_editor_readonly_lbl.hide()
            panel._show_no_show_all_box(panel.day_editor_controls_box)
            panel.selected_day_target_lbl.set_text(
                tr(lang, "day_target_fmt", day=day_label)
            )
            panel.selected_day_sub_lbl.set_text(
                tr(
                    lang,
                    (
                        "day_pinned_locks_sub"
                        if selected_slot.is_custom
                        else "day_auto_pin_sub"
                    ),
                )
            )

            # Rebalance banner when Auto-balance mode and this day is pinned with other unpinned working days
            other_unpinned = [
                s
                for s in plan.slots
                if s.is_editable
                and not s.is_off
                and not s.is_custom
                and s.date != selected_slot.date
            ]
            if (
                not panel._draft_manual_enabled
                and selected_slot.is_custom
                and other_unpinned
            ):
                panel.day_rebalance_banner.set_text(
                    tr(
                        lang,
                        "day_rebalance_banner_fmt",
                        count=len(other_unpinned),
                        per_day=format_compact_hours(plan.auto_per_day_hours * 3600.0),
                    )
                )
                panel.day_rebalance_banner.show()
            else:
                panel.day_rebalance_banner.hide()

            if selected_slot.is_custom:
                panel.reset_auto_btn.set_label(tr(lang, "unpin_back_to_auto"))
                panel.reset_auto_btn.show()
                panel.copy_workdays_btn.hide()
            else:
                panel.reset_auto_btn.hide()
                panel.copy_workdays_btn.show()

            sel_min = max(0, int(round(selected_slot.target_hours * 60.0)))
            if selected_slot.can_toggle_off and not selected_slot.is_off:
                can_off, off_reason, off_min_days, off_hrs = (
                    panel._check_can_add_off_day(add_skipped_date=selected_slot.date)
                )

            panel._syncing_day_controls = True
            try:
                panel.day_target_stepper.set_minutes(
                    sel_min,
                    notify=False,
                    allow_zero=(
                        not panel._draft_manual_enabled and not selected_slot.is_custom
                    ),
                )
                panel.day_target_stepper.set_sensitive(not selected_slot.is_off)
                panel.day_off_switch.set_active(selected_slot.is_off)
                panel.day_off_switch.set_sensitive(
                    selected_slot.can_toggle_off and (selected_slot.is_off or can_off)
                )
                if not selected_slot.can_toggle_off:
                    panel.day_off_switch.set_tooltip_text(
                        tr(lang, "day_today_counted_off_tip")
                    )
                elif not selected_slot.is_off and not can_off:
                    panel.day_off_switch.set_tooltip_text(
                        panel._format_off_limit_message(
                            off_reason, off_min_days, off_hrs
                        )
                    )
                else:
                    panel.day_off_switch.set_tooltip_text("")
            finally:
                panel._syncing_day_controls = False

    # Card 3: PERIOD SUMMARY
    target_str = format_compact_hours(plan.target_hours * 3600.0)
    achieved_str = format_compact_hours(plan.achieved_total_hours * 3600.0)
    rem_str = format_compact_hours(plan.remaining_to_target_hours * 3600.0)
    planned_str = format_compact_hours(plan.planned_total_hours * 3600.0)

    panel._summary_metric_lbls["target"][1].set_text(
        _format_hm_padded(plan.target_hours * 3600.0)
    )
    panel._summary_metric_lbls["achieved"][1].set_text(
        _format_hm_padded(plan.achieved_total_hours * 3600.0)
    )
    panel._summary_metric_lbls["remaining"][1].set_text(
        _format_hm_padded(plan.remaining_to_target_hours * 3600.0)
    )
    panel._summary_metric_lbls["counted"][1].set_text(f"{plan.counted_days_so_far} / 7")

    ach_frac = (
        (plan.achieved_total_hours / plan.target_hours)
        if plan.target_hours > 0
        else 0.0
    )
    pln_frac = (
        (plan.planned_total_hours / plan.target_hours) if plan.target_hours > 0 else 0.0
    )
    panel.goals_plan_bar.set_fractions(
        ach_frac, pln_frac, is_shortfall=(plan.shortfall_hours > 0.0)
    )

    panel.goals_planned_total_lbl.set_text(
        tr(
            lang,
            "planned_total_fmt",
            planned=_format_hm_padded(plan.planned_total_hours * 3600.0),
            target=target_str,
        )
    )
    p_ctx = panel.goals_planned_total_lbl.get_style_context()
    st_ctx = panel.goals_status_pill.get_style_context()
    p_ctx.remove_class("error")
    st_ctx.remove_class("ok")
    st_ctx.remove_class("error")

    if plan.is_valid:
        st_ctx.add_class("ok")
        panel.goals_status_pill.set_text(tr(lang, "plan_meets_target_pill"))
    else:
        st_ctx.add_class("error")
        p_ctx.add_class("error")
        if plan.invalid_reason == "shortfall":
            panel.goals_status_pill.set_text(
                tr(
                    lang,
                    "plan_short_by_pill_fmt",
                    short=format_compact_hours(plan.shortfall_hours * 3600.0),
                )
            )
        elif plan.invalid_reason == "no_working_days":
            panel.goals_status_pill.set_text(tr(lang, "plan_no_working_pill"))
        else:
            panel.goals_status_pill.set_text(tr(lang, "plan_exceeds_24h_pill"))

    # Blocking Error Alert Card
    err_msg = ""
    if plan.invalid_reason == "no_working_days":
        err_msg = tr(lang, "goals_no_working_days_warn")
    elif plan.invalid_reason == "exceeds_24h":
        err_msg = tr(
            lang,
            "goals_auto_exceeds_24h_fmt",
            per_day=format_compact_hours(plan.auto_per_day_hours * 3600.0),
        )
    elif plan.invalid_reason == "shortfall":
        if panel._draft_manual_enabled:
            unpinned_w = [
                s
                for s in plan.slots
                if s.is_editable and not s.is_off and not s.is_custom
            ]
            pinned_h = sum(
                s.target_hours
                for s in plan.slots
                if s.is_editable and not s.is_off and s.is_custom
            )
            needed_h = max(
                0.0, plan.target_hours - plan.achieved_prior_hours - pinned_h
            )
            min_daily_min = (
                math.ceil((needed_h / max(1, len(unpinned_w))) * 60.0)
                if unpinned_w
                else 0
            )
            err_msg = tr(
                lang,
                "goals_shortfall_fixed_err_fmt",
                short=format_compact_hours(plan.shortfall_hours * 3600.0),
                target=target_str,
                min_daily=_format_hm_colon(min_daily_min),
            )
        else:
            err_msg = tr(
                lang,
                "goals_shortfall_pinned_err_fmt",
                short=format_compact_hours(plan.shortfall_hours * 3600.0),
                target=target_str,
            )

    if err_msg:
        panel.goals_error_lbl.set_text(err_msg)
        panel._show_no_show_all_box(panel.goals_error_box)
    else:
        panel.goals_error_box.hide()

    # Card 4: Off days
    for wd, btn in panel._weekly_off_buttons.items():
        ctx = btn.get_style_context()
        if wd in panel._draft_off_weekdays:
            ctx.add_class("active")
        else:
            ctx.remove_class("active")

    for child in panel.one_off_chips_box.get_children():
        panel.one_off_chips_box.remove(child)
    for iso in panel._draft_skipped_dates[:3]:
        try:
            dt = datetime.date.fromisoformat(iso)
            lbl = dt.strftime("%b %-d")
        except ValueError:
            lbl = iso
        chip = Gtk.Button(label=f"{lbl} ×")
        chip.get_style_context().add_class("xattendo-date-chip")
        chip.connect("clicked", lambda _b, d=iso: panel._remove_skipped_date(d))
        panel.one_off_chips_box.pack_start(chip, False, False, 0)
    panel.one_off_chips_box.show_all()

    sum_parts = []
    if panel._draft_off_weekdays:
        sum_parts.append(
            ", ".join(
                tr(lang, f"wd_short_{wd}") for wd in sorted(panel._draft_off_weekdays)
            )
        )
    if panel._draft_skipped_dates:
        n_dates = len(panel._draft_skipped_dates)
        d_key = "dates_count_one" if n_dates == 1 else "dates_count_many"
        sum_parts.append(tr(lang, d_key, count=n_dates))
    panel.off_days_summary_lbl.set_text(
        " · ".join(sum_parts) if sum_parts else tr(lang, "none_set_label")
    )

    # Transient amber warning inside Off Days card (blocked off-day)
    warn_msg = panel._goals_transient_warning
    if (
        not warn_msg
        and selected_slot is not None
        and selected_slot.is_editable
        and not selected_slot.is_off
        and selected_slot.can_toggle_off
        and not can_off
    ):
        warn_msg = panel._format_off_limit_message(off_reason, off_min_days, off_hrs)

    if warn_msg:
        panel.goals_limit_lbl.set_text(warn_msg)
        panel.goals_limit_lbl.show()
    else:
        panel.goals_limit_lbl.set_text("")
        panel.goals_limit_lbl.hide()

    # Save button state & label
    if plan.is_valid:
        panel.save_btn.set_sensitive(True)
        panel.save_btn.set_label(tr(lang, "save"))
        panel.save_btn.set_tooltip_text("")
    else:
        panel.save_btn.set_sensitive(False)
        panel.save_btn.set_label(tr(lang, "save_fix_plan_first"))
        panel.save_btn.set_tooltip_text(err_msg)
