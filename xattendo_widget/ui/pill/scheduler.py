"""Notification milestone evaluator and account sync / update scheduler for PillWindow."""

import datetime
import math
import time
from typing import Callable, Optional, Set, Tuple

try:
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib
except (ImportError, ValueError):
    GLib = None

from xattendo_widget.constants import UPDATE_UNLOCK_CHECK_COOLDOWN_SECONDS
from xattendo_widget.core.calculator import (
    campus_today,
    format_compact_hours,
    resolve_period_bounds,
)
from xattendo_widget.i18n import tr
from xattendo_widget.models import DailyTargetProgress, LinkedAccountsState, UserConfig
from xattendo_widget.services.dev_logger import log_dev_event
from xattendo_widget.services.update_service import UpdateInfo


class NotificationEvaluator:
    """Evaluates daily and period goal milestones with event-key deduplication."""

    def __init__(self, triggered_events: Optional[Set[str]] = None) -> None:
        self.triggered_events: Set[str] = (
            triggered_events if triggered_events is not None else set()
        )

    def evaluate(
        self,
        cfg: UserConfig,
        daily: DailyTargetProgress,
        today_net: float,
        p_net: float,
        target_h: float,
        p_start: str,
        daily_done_at_str: str,
        notify_fn: Callable[[str, str, bool], None],
        today_iso: Optional[str] = None,
    ) -> None:
        lang = cfg.language
        t_iso = today_iso or campus_today().isoformat()

        if not daily.is_off_day and daily.daily_target_seconds > 0:
            daily_target_str = format_compact_hours(daily.daily_target_seconds)
            if daily.done and cfg.goal_reached_notify:
                key = f"{t_iso}-daily-done"
                if key not in self.triggered_events:
                    self.triggered_events.add(key)
                    if daily_done_at_str:
                        body = tr(
                            lang,
                            "notif_daily_done_body_at",
                            target=daily_target_str,
                            time=daily_done_at_str,
                            logged=format_compact_hours(today_net),
                        )
                    else:
                        body = tr(
                            lang,
                            "notif_daily_done_body",
                            target=daily_target_str,
                            logged=format_compact_hours(today_net),
                        )
                    notify_fn(
                        tr(lang, "notif_daily_done_title"),
                        body,
                        cfg.notifications_enabled,
                    )
            elif not daily.done and cfg.almost_goal_enabled:
                rem_daily_min = math.ceil(daily.remaining_today_seconds / 60.0)
                if 0 < rem_daily_min <= cfg.almost_goal_minutes:
                    key = f"{t_iso}-daily-almost"
                    if key not in self.triggered_events:
                        self.triggered_events.add(key)
                        notify_fn(
                            tr(lang, "notif_daily_almost_title"),
                            tr(
                                lang,
                                "notif_daily_almost_body",
                                minutes=rem_daily_min,
                                target=daily_target_str,
                            ),
                            cfg.notifications_enabled,
                        )

        rem_min = math.ceil(max(0.0, target_h * 3600.0 - p_net) / 60.0)
        goal_str = format_compact_hours(target_h * 3600.0)
        period_key = p_start or t_iso

        if rem_min == 0 and cfg.goal_reached_notify:
            key = f"{period_key}-goal-reached"
            if key not in self.triggered_events:
                self.triggered_events.add(key)
                notify_fn(
                    tr(lang, "notif_goal_title"),
                    tr(
                        lang,
                        "notif_goal_body",
                        goal=goal_str,
                        logged=format_compact_hours(p_net),
                    ),
                    cfg.notifications_enabled,
                )


class SyncUpdateScheduler:
    """Manages periodic account syncs, period-bound caching, and update checks."""

    def __init__(self, pill) -> None:
        self.pill = pill

    def schedule_account_sync(self) -> None:
        if self.pill._sync_source_id is not None:
            GLib.source_remove(self.pill._sync_source_id)
            self.pill._sync_source_id = None
        if not self.pill.simulate:
            interval = max(30, self.pill.config_service.config.refresh_interval_seconds)
            self.pill._sync_source_id = GLib.timeout_add_seconds(
                interval, self.on_sync_timer
            )

    def on_sync_timer(self) -> bool:
        self.sync_accounts()
        return True

    def resolved_period_bounds(self) -> Tuple[datetime.date, datetime.date]:
        cfg = self.pill.config_service.config
        return resolve_period_bounds(
            linked=self.pill.linked_state,
            period_start_weekday=cfg.period_start_weekday,
            cached_period_start=cfg.cached_period_start,
            cached_period_end=cfg.cached_period_end,
        )

    def sync_accounts(self, force: bool = False) -> None:
        if self.pill.simulate or (self.pill._syncing and not force):
            return
        self.pill._syncing = True
        if force:
            self.pill._manual_sync_pulse = True
        if hasattr(self.pill, "island_animator"):
            self.pill.island_animator.set_syncing(True)
        self.pill._sync_gen += 1
        gen = self.pill._sync_gen
        cfg = self.pill.config_service.config

        def on_done(state: LinkedAccountsState) -> None:
            GLib.idle_add(self.on_accounts_synced, state, gen)

        self.pill.account_linker.sync_async(
            browser_pref=cfg.browser_preference,
            intra_login=cfg.intra_login,
            attendo_token=cfg.attendo_token,
            intra_cookie=cfg.intra_cookie,
            on_result=on_done,
            period_start_weekday=cfg.period_start_weekday,
            cached_period_start=cfg.cached_period_start,
            cached_period_end=cfg.cached_period_end,
        )

    def on_accounts_synced(
        self, state: LinkedAccountsState, gen: Optional[int] = None
    ) -> bool:
        if gen is not None and gen != self.pill._sync_gen:
            return False
        self.pill._syncing = False
        if hasattr(self.pill, "island_animator"):
            self.pill.island_animator.set_syncing(False)
            if getattr(self.pill, "_manual_sync_pulse", False):
                self.pill._manual_sync_pulse = False
                self.pill.island_animator.trigger_pulse("sync", duration_ms=700)
        self.pill.linked_state = state
        if state.attendo_linked and state.current_period is not None:
            cp = state.current_period
            s_str = (cp.start or "")[:10]
            e_str = (cp.end or "")[:10]
            if len(s_str) == 10 and len(e_str) == 10:
                try:
                    datetime.date.fromisoformat(s_str)
                    datetime.date.fromisoformat(e_str)
                    cfg = self.pill.config_service.config
                    if (
                        cfg.cached_period_start != s_str
                        or cfg.cached_period_end != e_str
                    ):
                        cfg.cached_period_start = s_str
                        cfg.cached_period_end = e_str
                        self.pill.config_service.save(notify=False)
                except ValueError:
                    pass
        if not self.pill.simulate:
            try:
                self.pill.session_tracker.reconcile_calibration_with_sync(state)
                self.pill.local_snapshot = self.pill.session_tracker.poll(
                    closing=False,
                    period_bounds=self.resolved_period_bounds(),
                    onboarding_completed=self.pill.config_service.config.onboarding_completed,
                )
                self.pill._last_poll_mono = time.monotonic()
            except Exception as exc:
                log_dev_event("sync", "post_sync_poll_error", {"error": str(exc)})
        snap = self.pill.local_snapshot
        log_dev_event(
            "sync",
            "accounts_synced",
            {
                "attendo_linked": state.attendo_linked,
                "attendo_error": state.attendo_error,
                "intra_linked": state.intra_linked,
                "intra_error": state.intra_error,
                "attendo_live_sec": state.attendo_live_seconds,
                "attendo_rec_today_sec": state.attendo_recorded_today_seconds,
                "intra_today_sec": state.intra_today_seconds,
                "local_net_sec": round(snap.today.net_seconds, 1) if snap else None,
                "local_locked_sec": round(snap.today.locked_seconds, 1) if snap else None,
                "today_calibrated": bool(snap and snap.today_calibrated),
                "calibration_pending": bool(snap and snap.calibration_pending),
            },
        )
        self.pill.settings_win.update_linked_status(state)
        self.pill._on_tick()
        return False

    def trigger_update_check(self) -> None:
        if self.pill.simulate or not self.pill.update_service.is_configured:
            return
        self.pill._last_update_check_mono = time.monotonic()
        self.pill.update_service.check_async(self.on_startup_update_check)

    def maybe_check_updates(self, min_interval: float) -> None:
        if self.pill.simulate or not self.pill.update_service.is_configured:
            return
        now_mono = time.monotonic()
        if (
            self.pill._last_update_check_mono is not None
            and (now_mono - self.pill._last_update_check_mono) < min_interval
        ):
            return
        self.trigger_update_check()

    def on_manual_refresh(self) -> None:
        if self.pill.simulate and hasattr(self.pill, "island_animator"):
            self.pill.island_animator.set_syncing(True)
            self.pill.island_animator.trigger_pulse("sync", duration_ms=700)
            GLib.timeout_add(
                650,
                lambda: (
                    not getattr(self.pill, "_cleaned_up", False)
                    and self.pill.island_animator.set_syncing(False),
                    False,
                )[1],
            )
            return
        self.sync_accounts(force=True)
        self.maybe_check_updates(15.0)

    def on_workstation_unlocked(self) -> bool:
        self.maybe_check_updates(UPDATE_UNLOCK_CHECK_COOLDOWN_SECONDS)
        if hasattr(self.pill, "island_animator"):
            self.pill.island_animator.trigger_pulse("unlock", duration_ms=700)
        return False

    def on_periodic_update_check(self) -> bool:
        self.trigger_update_check()
        return True

    def on_startup_update_check(
        self,
        remote_version: Optional[str],
        download_url: Optional[str],
        _error: Optional[str],
    ) -> None:
        if remote_version and download_url:
            info = self.pill.update_service.latest_info or UpdateInfo(
                version=remote_version,
                download_url=download_url,
                mandatory=True,
            )
            GLib.idle_add(self.pill._apply_pending_update, info)

    def apply_pending_update(self, info: UpdateInfo) -> bool:
        if getattr(self.pill, "_cleaned_up", False):
            return False
        if getattr(self.pill.popup_win, "_updating", False):
            return False
        if self.pill._pending_update == info:
            return False
        self.pill._pending_update = info
        self.pill.popup_win.set_pending_update(info)
        self.pill.settings_win.set_available_update(info.version, info.download_url)

        if self.pill._notified_update_ver != info.version:
            self.pill._notified_update_ver = info.version
            lang = self.pill.config_service.config.language
            if info.mandatory:
                self.pill.system_service.notify(
                    tr(lang, "notif_force_update_title"),
                    tr(lang, "notif_force_update_body", version=info.version),
                    self.pill.config_service.config.notifications_enabled,
                )
                if not self.pill.simulate and not self.pill.popup_win.get_visible():
                    self.pill.history_win.hide()
                    self.pill.onboarding_win.hide()
                    self.pill.popup_win.toggle_near(
                        self.pill,
                        self.pill._current_local_for_ui(),
                        self.pill.linked_state,
                    )
            else:
                self.pill.system_service.notify(
                    tr(lang, "notif_update_title"),
                    tr(lang, "notif_update_body", version=info.version),
                    self.pill.config_service.config.notifications_enabled,
                )

        self.pill._on_tick()
        return False
