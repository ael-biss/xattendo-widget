"""Runtime tick state aggregation and presentation view model for PillWindow."""

from dataclasses import dataclass
import time
from typing import Optional

from xattendo_widget.core.calculator import (
    calculate_daily_average_target,
    campus_now,
    campus_today,
    compute_effective_today_metrics,
    format_compact_hours,
    format_eta_clock,
    format_hms,
    merge_period_progress,
)
from xattendo_widget.i18n import tr
from xattendo_widget.models import (
    DailyTargetProgress,
    LinkedAccountsState,
    LocalTrackerSnapshot,
    SessionRecord,
    UserConfig,
)
from xattendo_widget.services.update_service import UpdateInfo
from xattendo_widget.services.x11_topbar import BUTTON1_MASK, BUTTON2_MASK


@dataclass(frozen=True)
class PillTickViewModel:
    ring_fraction: float
    ring_state: str
    style_class: Optional[str]
    name_text: Optional[str]
    time_text: str
    eta_text: Optional[str]
    tooltip_text: Optional[str]
    update_required: bool
    locked_now: bool
    today_net: float
    period_net: float
    target_hours: float
    period_start: str
    daily: DailyTargetProgress
    daily_done_at_str: Optional[str]
    was_daily_done: Optional[bool]


def resolve_local_for_ui(
    base: Optional[LocalTrackerSnapshot],
    last_poll_mono: float,
    simulate: Optional[str],
    now_mono: Optional[float] = None,
) -> Optional[LocalTrackerSnapshot]:
    """Interpolate live session elapsed seconds between 2s tracker polls."""
    if base is None:
        return None
    if simulate or last_poll_mono <= 0.0:
        return base
    cur = base.current_session
    if cur is None or not cur.live:
        return base
    now_val = time.monotonic() if now_mono is None else now_mono
    elapsed = max(0.0, min(5.0, now_val - last_poll_mono))
    if elapsed < 0.05:
        return base

    add_lock = elapsed if cur.locked_now else 0.0
    add_net = 0.0 if cur.locked_now else elapsed
    new_cur = SessionRecord(
        host=cur.host,
        session_id=cur.session_id,
        start_ts=cur.start_ts,
        end_ts=cur.end_ts + elapsed,
        live=cur.live,
        locked_now=cur.locked_now,
        gross_sec=cur.gross_sec + elapsed,
        locked_sec=cur.locked_sec + add_lock,
        net_sec=cur.net_sec + add_net,
        lock_count=cur.lock_count,
        intervals=cur.intervals,
    )

    def _bump(wt):
        return type(wt)(
            net_seconds=wt.net_seconds + add_net,
            locked_seconds=wt.locked_seconds + add_lock,
            gross_seconds=wt.gross_seconds + elapsed,
            sessions=wt.sessions,
        )

    return LocalTrackerSnapshot(
        now_ts=base.now_ts + elapsed,
        current_session=new_cur,
        today=_bump(base.today),
        period_start=base.period_start,
        period_end=base.period_end,
        period=_bump(base.period),
        week=_bump(base.week),
        month=_bump(base.month),
        today_locks=base.today_locks,
        recent_sessions=base.recent_sessions,
        calibration_pending=base.calibration_pending,
        calibration_ready_to_snapshot=base.calibration_ready_to_snapshot,
        calibration_dismissed=base.calibration_dismissed,
        today_calibrated=base.today_calibrated,
        today_baseline_seconds=base.today_baseline_seconds,
    )


def compute_pill_tick_state(
    local: LocalTrackerSnapshot,
    linked: Optional[LinkedAccountsState],
    cfg: UserConfig,
    pending_update: Optional[UpdateInfo],
    daily_done_at_str: Optional[str],
    was_daily_done: Optional[bool],
    now_clock_str: Optional[str] = None,
) -> PillTickViewModel:
    """Compute pure pill presentation state from local snapshot, linked accounts, and config."""
    lang = cfg.language
    today_net, _today_gross, _today_locked = compute_effective_today_metrics(
        local, linked
    )
    daily = calculate_daily_average_target(
        local,
        linked,
        today_net,
        fallback_target_hours=cfg.period_target_hours,
        manual_daily_target_enabled=cfg.manual_daily_target_enabled,
        manual_daily_target_minutes=cfg.manual_daily_target_minutes,
        off_weekdays=cfg.off_weekdays,
        skipped_dates=cfg.skipped_dates,
        manual_daily_targets=cfg.manual_daily_targets,
        skip_off_days_in_period=True,
        date_daily_targets=cfg.date_daily_targets,
        unskipped_dates=cfg.unskipped_dates,
    )
    p_net, target_h, p_start, _p_end, pct, _left_h = merge_period_progress(
        local.period.net_seconds,
        today_net,
        linked,
        fallback_target_hours=cfg.period_target_hours,
        default_start=local.period_start,
        default_end=local.period_end,
    )

    locked_now = bool(local.current_session and local.current_session.locked_now)
    if daily.is_off_day:
        ring_fraction, ring_state, style_class, name_text = (
            1.0,
            "off",
            "off-day-mode",
            tr(lang, "pill_off"),
        )
    elif daily.done:
        ring_fraction, ring_state, style_class, name_text = (
            1.0,
            "done",
            "goal-reached",
            tr(lang, "pill_done"),
        )
    elif locked_now:
        ring_fraction, ring_state, style_class, name_text = (
            daily.fraction,
            "locked",
            "locked-mode",
            tr(lang, "pill_locked"),
        )
    else:
        ring_fraction, ring_state, style_class, name_text = (
            daily.fraction,
            "active",
            None,
            None,
        )

    if cfg.pill_display_mode == "hours":
        time_text = format_compact_hours(today_net)
    elif cfg.pill_display_mode == "period_pct":
        time_text = f"{pct:.0f}%"
    else:
        time_text = format_hms(today_net)

    next_done_at = daily_done_at_str
    if not daily.is_off_day and was_daily_done is False and daily.done:
        next_done_at = now_clock_str or campus_now().strftime("%H:%M")
    elif not daily.done or daily.is_off_day:
        next_done_at = None
    next_was_done = daily.done if not daily.is_off_day else None

    eta_text: Optional[str] = None
    tooltip_text: Optional[str] = None
    update_required = pending_update is not None
    if pending_update is not None:
        ver_clean = pending_update.version.lstrip("vV")
        eta_text = tr(lang, "pill_update_badge", version=f"v{ver_clean}")
        tooltip_text = tr(lang, "notif_force_update_body", version=f"v{ver_clean}")
    elif daily.is_off_day:
        tooltip_text = tr(lang, "pace_off_day_text")
    elif (
        cfg.show_pill_eta
        and not daily.done
        and not locked_now
        and daily.daily_target_seconds > 0
    ):
        eta_str = format_eta_clock(local.now_ts, daily.remaining_today_seconds)
        eta_text = f"→ {eta_str}"
        tooltip_text = (
            f"{format_compact_hours(today_net)} / {format_compact_hours(daily.daily_target_seconds)}"
            f" · {tr(lang, 'goal_eta_badge', eta=eta_str)}"
        )
    elif cfg.show_pill_eta and daily.done and next_done_at:
        eta_text = f"✓ {next_done_at}"
        tooltip_text = tr(lang, "pace_done_at_text", time=next_done_at)
    elif daily.done:
        tooltip_text = tr(lang, "pace_done_text")
    elif daily.daily_target_seconds > 0:
        eta_str = format_eta_clock(local.now_ts, daily.remaining_today_seconds)
        tooltip_text = (
            f"{format_compact_hours(today_net)} / {format_compact_hours(daily.daily_target_seconds)}"
            f" · {tr(lang, 'goal_eta_badge', eta=eta_str)}"
        )

    return PillTickViewModel(
        ring_fraction=ring_fraction,
        ring_state=ring_state,
        style_class=style_class,
        name_text=name_text,
        time_text=time_text,
        eta_text=eta_text,
        tooltip_text=tooltip_text,
        update_required=update_required,
        locked_now=locked_now,
        today_net=today_net,
        period_net=p_net,
        target_hours=target_h,
        period_start=p_start,
        daily=daily,
        daily_done_at_str=next_done_at,
        was_daily_done=next_was_done,
    )


def run_pill_tick(pill) -> bool:
    """Execute one 1-second UI tick on PillWindow."""
    if pill._top_bar_mode:
        pill._update_env_visibility()
        if pill._raw_dragging and pill._x11_monitor:
            ptr = pill._x11_monitor.query_pointer()
            if ptr is not None:
                expected_mask = (
                    BUTTON1_MASK if pill._raw_drag_button == 1 else BUTTON2_MASK
                )
                if (ptr[2] & expected_mask) == 0:
                    pill._finish_raw_drag(pill._raw_drag_button)

    now_mono = time.monotonic()
    if not pill.simulate and (now_mono - pill._last_poll_mono) >= 2.0:
        pill._last_poll_mono = now_mono
        try:
            pill.local_snapshot = pill.session_tracker.poll(
                closing=False,
                period_bounds=pill._resolved_period_bounds(),
                onboarding_completed=pill.config_service.config.onboarding_completed,
            )
        except Exception:
            pass

    today = campus_today()
    if today != pill._last_campus_day:
        pill._last_campus_day = today
        pill._daily_done_at_str = None
        pill._was_daily_done = None
        pill.triggered_events.clear()
        pill.sync_accounts()

    local = pill._current_local_for_ui()
    if local is None:
        return True

    cfg = pill.config_service.config
    vm = compute_pill_tick_state(
        local,
        pill.linked_state,
        cfg,
        pill._pending_update,
        pill._daily_done_at_str,
        pill._was_daily_done,
    )
    pill._daily_done_at_str = vm.daily_done_at_str
    pill._was_daily_done = vm.was_daily_done
    pill._ring_base_fraction = vm.ring_fraction
    pill._ring_base_state = vm.ring_state

    ctx = pill.pill.get_style_context()
    for cls_name in ("goal-reached", "locked-mode", "off-day-mode", "update-required"):
        ctx.remove_class(cls_name)
    if vm.style_class:
        ctx.add_class(vm.style_class)
    if vm.update_required:
        ctx.add_class("update-required")

    pill.ring_widget.set_state(vm.ring_fraction, vm.ring_state)
    pill.island_animator.update_name_segment(vm.name_text)
    pill.time_lbl.set_text(vm.time_text)
    pill.island_animator.update_eta_segment(vm.eta_text)
    pill.island_animator.observe_tick_transition(vm.daily.done, vm.locked_now)
    if vm.tooltip_text is not None:
        pill.pill.set_tooltip_text(vm.tooltip_text)

    pill._check_notifications(
        vm.daily, vm.today_net, vm.period_net, vm.target_hours, vm.period_start
    )

    if pill._should_idle_flash(vm.locked_now):
        idle_sec = pill._get_effective_idle_seconds()
        pill._start_idle_flash()
        pill._apply_idle_flash_visuals()
        if idle_sec is not None:
            pill.pill.set_tooltip_text(
                tr(cfg.language, "idle_flash_tooltip", idle=format_hms(idle_sec))
            )
    else:
        pill._stop_idle_flash()

    if pill.popup_win.get_visible():
        pill.popup_win.update_content(
            local, pill.linked_state, daily_done_at=pill._daily_done_at_str
        )
    if pill.history_win.get_visible():
        pill.history_win.update_data(local, pill.linked_state)

    return True
