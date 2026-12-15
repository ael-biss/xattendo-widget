"""Goals tab user interaction handlers and plan helpers for SettingsPanel."""

import datetime
from typing import Optional, Tuple

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.constants import (
    DEFAULT_MANUAL_DAILY_TARGET_MINUTES,
    MAX_PERIOD_TARGET_HOURS,
    MIN_PERIOD_TARGET_HOURS,
)
from xattendo_widget.core.calculator import (
    campus_today,
    can_add_off_day,
    compute_effective_today_metrics,
    compute_period_goals_plan,
    format_compact_hours,
)
from xattendo_widget.i18n import tr
from xattendo_widget.models import PeriodGoalsPlan


def on_period_target_changed(panel, minutes: int) -> None:
    panel._draft_period_target_hours = max(
        MIN_PERIOD_TARGET_HOURS,
        min(MAX_PERIOD_TARGET_HOURS, round(minutes / 60.0, 2)),
    )
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def on_goal_mode_selected(panel, mode_key: str) -> None:
    panel._draft_manual_enabled = mode_key == "fixed"
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def on_default_target_changed(panel, minutes: int) -> None:
    panel._draft_default_target_min = minutes
    panel._draft_manual_enabled = True
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def on_reset_all_to_auto(panel, _btn: Gtk.Button) -> None:
    if panel._draft_manual_enabled:
        panel._draft_manual_enabled = False
        plan = compute_goals_plan(
            panel,
        )
        rem_dates = [
            s.date for s in plan.slots if s.status != "past_done" and not s.is_off
        ]
        if rem_dates and all(d in panel._draft_date_targets for d in rem_dates):
            panel._draft_date_targets.clear()
            panel._draft_day_targets.clear()
    else:
        panel._draft_date_targets.clear()
        panel._draft_day_targets.clear()
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def select_goal_slot(panel, slot_idx: int) -> None:
    if not (0 <= slot_idx < len(panel._current_goal_slots)):
        return
    slot_date = panel._current_goal_slots[slot_idx].date
    if panel._selected_goal_date == slot_date:
        panel._selected_goal_date = None
    else:
        panel._selected_goal_date = slot_date
    panel._refresh_goals_ui()


def on_selected_day_target_changed(panel, minutes: int) -> None:
    if panel._syncing_day_controls or not panel._selected_goal_date:
        return
    panel._draft_date_targets[panel._selected_goal_date] = minutes
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def format_off_limit_message(panel, reason: str, min_days: int, hrs: float) -> str:
    lang = panel._lang()
    if reason == "weekly_limit":
        return tr(
            lang,
            "goals_off_limit_weekly_fmt",
            min_days=min_days,
            target=format_compact_hours(hrs * 3600.0),
        )
    if reason == "shortfall_limit":
        plan = compute_goals_plan(
            panel,
        )
        return tr(
            lang,
            "goals_off_limit_shortfall_fmt",
            short=format_compact_hours(hrs * 3600.0),
            target=format_compact_hours(plan.target_hours * 3600.0),
        )
    return tr(
        lang,
        "goals_off_limit_period_fmt",
        left=format_compact_hours(hrs * 3600.0),
        min_days=min_days,
    )


def current_today_net_sec(panel) -> float:
    if panel._local_snapshot is None:
        return 0.0
    return compute_effective_today_metrics(panel._local_snapshot, panel._linked_state)[
        0
    ]


def check_can_add_off_day(
    panel,
    add_weekday: Optional[int] = None,
    add_skipped_date: Optional[str] = None,
) -> Tuple[bool, str, int, float]:
    return can_add_off_day(
        local=panel._local_snapshot,
        linked=panel._linked_state,
        fallback_target_hours=panel._draft_period_target_hours,
        off_weekdays=panel._draft_off_weekdays,
        skipped_dates=panel._draft_skipped_dates,
        unskipped_dates=panel._draft_unskipped_dates,
        skip_off_days_in_period=True,
        add_weekday=add_weekday,
        add_skipped_date=add_skipped_date,
        manual_daily_target_enabled=panel._draft_manual_enabled,
        manual_daily_target_minutes=panel._draft_default_target_min,
        date_daily_targets=panel._draft_date_targets,
        manual_daily_targets=panel._draft_day_targets,
        today_net_sec=current_today_net_sec(
            panel,
        ),
    )


def on_weekly_off_btn_clicked(panel, wd: int) -> None:
    if wd in panel._draft_off_weekdays:
        panel._draft_off_weekdays.discard(wd)
        panel._goals_transient_warning = ""
        panel._refresh_goals_ui()
        return
    allowed, reason, min_days, hrs = check_can_add_off_day(panel, add_weekday=wd)
    if not allowed:
        panel._goals_transient_warning = format_off_limit_message(
            panel, reason, min_days, hrs
        )
        panel._refresh_goals_ui()
        return
    panel._draft_off_weekdays.add(wd)
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def on_day_off_toggled(panel, sw: Gtk.Switch, _pspec) -> None:
    if panel._syncing_day_controls or not panel._selected_goal_date:
        return
    iso = panel._selected_goal_date
    try:
        wd = datetime.date.fromisoformat(iso).weekday()
    except ValueError:
        return

    if sw.get_active():
        allowed, reason, min_days, hrs = check_can_add_off_day(
            panel, add_skipped_date=iso
        )
        if not allowed:
            panel._syncing_day_controls = True
            try:
                sw.set_active(False)
            finally:
                panel._syncing_day_controls = False
            panel._goals_transient_warning = format_off_limit_message(
                panel, reason, min_days, hrs
            )
            panel._refresh_goals_ui()
            return
        if iso in panel._draft_unskipped_dates:
            panel._draft_unskipped_dates = [
                d for d in panel._draft_unskipped_dates if d != iso
            ]
        elif iso not in panel._draft_skipped_dates:
            panel._draft_skipped_dates = sorted([*panel._draft_skipped_dates, iso])
        panel._goals_transient_warning = ""
    else:
        if iso in panel._draft_skipped_dates:
            panel._draft_skipped_dates = [
                d for d in panel._draft_skipped_dates if d != iso
            ]
        if wd in panel._draft_off_weekdays and iso not in panel._draft_unskipped_dates:
            panel._draft_unskipped_dates = sorted([*panel._draft_unskipped_dates, iso])
        panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def on_copy_to_remaining_days(panel, _btn: Gtk.Button) -> None:
    val = panel.day_target_stepper.get_minutes()
    panel._goals_transient_warning = ""
    for slot in panel._current_goal_slots:
        if slot.is_editable and not slot.is_off:
            panel._draft_date_targets[slot.date] = val
    panel._refresh_goals_ui()


def on_reset_day_to_auto(panel, _btn: Gtk.Button) -> None:
    if (
        panel._selected_goal_date
        and panel._selected_goal_date in panel._draft_date_targets
    ):
        del panel._draft_date_targets[panel._selected_goal_date]
    elif panel._selected_goal_date:
        try:
            wd = datetime.date.fromisoformat(panel._selected_goal_date).weekday()
            panel._draft_day_targets.pop(wd, None)
        except ValueError:
            pass
    else:
        panel._draft_manual_enabled = False
        panel._draft_date_targets.clear()
        panel._draft_day_targets.clear()
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def on_add_date_clicked(panel, _btn: Gtk.Button) -> None:
    lang = panel._lang()
    dialog = Gtk.Dialog(
        title=tr(lang, "add_date_title"),
        transient_for=panel._get_parent_window(),
        modal=True,
    )
    dialog.get_style_context().add_class("xattendo-window")
    dialog.add_button(tr(lang, "cancel"), Gtk.ResponseType.CANCEL)
    add_btn = dialog.add_button(tr(lang, "add_date_confirm"), Gtk.ResponseType.OK)
    add_btn.get_style_context().add_class("xattendo-btn-primary")

    box = dialog.get_content_area()
    box.set_spacing(8)
    box.set_border_width(12)
    cal = Gtk.Calendar()
    today = campus_today()
    cal.select_month(today.month - 1, today.year)
    cal.select_day(today.day)
    box.pack_start(cal, True, True, 0)

    today_btn = Gtk.Button(label=tr(lang, "today_btn"))
    today_btn.get_style_context().add_class("xattendo-btn")
    today_btn.connect(
        "clicked",
        lambda *_: (
            cal.select_month(today.month - 1, today.year),
            cal.select_day(today.day),
        ),
    )
    box.pack_start(today_btn, False, False, 0)
    dialog.show_all()

    panel._date_dialog_open = True
    try:
        if dialog.run() == Gtk.ResponseType.OK:
            yr, mo, dy = cal.get_date()
            iso = datetime.date(yr, mo + 1, dy).isoformat()
            if iso not in panel._draft_skipped_dates:
                allowed, reason, min_days, hrs = check_can_add_off_day(
                    panel, add_skipped_date=iso
                )
                if not allowed:
                    panel._goals_transient_warning = format_off_limit_message(
                        panel, reason, min_days, hrs
                    )
                    panel._refresh_goals_ui()
                else:
                    panel._draft_unskipped_dates = [
                        d for d in panel._draft_unskipped_dates if d != iso
                    ]
                    panel._draft_skipped_dates = sorted(
                        [*panel._draft_skipped_dates, iso]
                    )
                    panel._goals_transient_warning = ""
                    panel._refresh_goals_ui()
    finally:
        dialog.destroy()
        panel._date_dialog_open = False


def remove_skipped_date(panel, iso_date: str) -> None:
    panel._draft_skipped_dates = [
        d for d in panel._draft_skipped_dates if d != iso_date
    ]
    panel._goals_transient_warning = ""
    panel._refresh_goals_ui()


def compute_goals_plan(panel) -> PeriodGoalsPlan:
    return compute_period_goals_plan(
        local=panel._local_snapshot,
        linked=panel._linked_state,
        today_net_sec=current_today_net_sec(
            panel,
        ),
        fallback_target_hours=panel._draft_period_target_hours,
        manual_daily_target_enabled=panel._draft_manual_enabled,
        manual_daily_target_minutes=panel._draft_default_target_min,
        off_weekdays=panel._draft_off_weekdays,
        skipped_dates=panel._draft_skipped_dates,
        unskipped_dates=panel._draft_unskipped_dates,
        date_daily_targets=panel._draft_date_targets,
        manual_daily_targets=panel._draft_day_targets,
        skip_off_days_in_period=True,
    )
