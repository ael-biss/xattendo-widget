"""General tab Accounts section and linked-status helpers for SettingsPanel."""

import time
from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from xattendo_widget.constants import ATTENDO_LOGIN_URL, DEFAULT_REFRESH_INTERVAL
from xattendo_widget.i18n import tr
from xattendo_widget.models import LinkedAccountsState, VALID_BROWSERS
from xattendo_widget.ui.settings.controls import make_divider, show_no_show_all_box


def build_accounts_section(panel) -> Gtk.Widget:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.get_style_context().add_class("xattendo-section")

    hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    panel.acc_sec_title = Gtk.Label(xalign=0)
    panel.acc_sec_title.get_style_context().add_class("xattendo-section-title")
    panel.acc_synced_lbl = Gtk.Label(xalign=1)
    panel.acc_synced_lbl.get_style_context().add_class("xattendo-hint")
    hdr_row.pack_start(panel.acc_sec_title, True, True, 0)
    hdr_row.pack_end(panel.acc_synced_lbl, False, False, 0)
    box.pack_start(hdr_row, False, False, 0)

    # Single-line compact status row: 42 Intra ● Linked   Attendo ● Linked
    status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    intra_grp = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
    intra_name_lbl = Gtk.Label(label="42 Intra", xalign=0)
    intra_name_lbl.get_style_context().add_class("xattendo-field-label")
    panel.intra_dot_lbl = Gtk.Label(label="●")
    panel.intra_dot_lbl.get_style_context().add_class("xattendo-account-dot")
    panel.intra_status_lbl = Gtk.Label(xalign=0)
    panel.intra_status_lbl.get_style_context().add_class("xattendo-account-state")
    intra_grp.pack_start(intra_name_lbl, False, False, 0)
    intra_grp.pack_start(panel.intra_dot_lbl, False, False, 0)
    intra_grp.pack_start(panel.intra_status_lbl, False, False, 0)

    att_grp = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
    att_name_lbl = Gtk.Label(label="Attendo", xalign=0)
    att_name_lbl.get_style_context().add_class("xattendo-field-label")
    panel.attendo_dot_lbl = Gtk.Label(label="●")
    panel.attendo_dot_lbl.get_style_context().add_class("xattendo-account-dot")
    panel.attendo_status_lbl = Gtk.Label(xalign=0)
    panel.attendo_status_lbl.get_style_context().add_class("xattendo-account-state")
    att_grp.pack_start(att_name_lbl, False, False, 0)
    att_grp.pack_start(panel.attendo_dot_lbl, False, False, 0)
    att_grp.pack_start(panel.attendo_status_lbl, False, False, 0)

    status_row.pack_start(intra_grp, False, False, 0)
    status_row.pack_start(att_grp, False, False, 4)
    box.pack_start(status_row, False, False, 0)

    # Full-width white primary CTA: Sync Now
    panel.sync_now_btn = Gtk.Button()
    panel.sync_now_btn.get_style_context().add_class("xattendo-btn-sync")
    panel.sync_now_btn.connect("clicked", lambda *_: panel.on_sync_accounts())
    box.pack_start(panel.sync_now_btn, False, False, 2)

    # Disclosure 1: Sign in & auto-sync (every X s/m)
    sync_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    panel.web_login_btn = Gtk.Button()
    panel.web_login_btn.get_style_context().add_class("xattendo-btn")
    panel.web_login_btn.connect("clicked", panel._on_web_login_clicked)
    sync_body.pack_start(panel.web_login_btn, False, False, 0)

    panel.recalibrate_btn = Gtk.Button()
    panel.recalibrate_btn.get_style_context().add_class("xattendo-btn")
    panel.recalibrate_btn.connect("clicked", panel._on_recalibrate_clicked)
    sync_body.pack_start(panel.recalibrate_btn, False, False, 0)

    int_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.refresh_int_lbl = Gtk.Label(xalign=0)
    panel.refresh_int_lbl.get_style_context().add_class("xattendo-field-label")
    panel.refresh_combo = Gtk.ComboBoxText()
    panel.refresh_combo.connect(
        "changed",
        lambda *_: refresh_acc_sync_summary(
            panel,
        ),
    )
    int_row.pack_start(panel.refresh_int_lbl, True, True, 0)
    int_row.pack_end(panel.refresh_combo, False, False, 0)
    sync_body.pack_start(int_row, False, False, 0)

    # Nested Disclosure 2: Browser & cookies
    adv_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    panel.browser_lbl = Gtk.Label(xalign=0)
    panel.browser_lbl.get_style_context().add_class("xattendo-hint")
    adv_body.pack_start(panel.browser_lbl, False, False, 0)

    panel.browser_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    panel.browser_row.set_homogeneous(True)
    for b in VALID_BROWSERS:
        btn = Gtk.Button()
        btn.get_style_context().add_class("xattendo-btn")
        btn.connect("clicked", lambda _b, br=b: select_browser(panel, br))
        panel.browser_row.pack_start(btn, True, True, 0)
        panel._browser_buttons[b] = btn
    adv_body.pack_start(panel.browser_row, False, False, 0)

    panel.period_start_day_lbl = Gtk.Label(xalign=0)
    panel.period_start_day_lbl.get_style_context().add_class("xattendo-hint")
    adv_body.pack_start(panel.period_start_day_lbl, False, False, 0)

    panel.period_day_row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
    panel.period_day_row1.set_homogeneous(True)
    for wd in (None, 0, 1, 2):
        btn = Gtk.Button()
        btn.connect("clicked", lambda _b, w=wd: panel._select_period_start_day(w))
        panel.period_day_row1.pack_start(btn, True, True, 0)
        panel._period_day_buttons[wd] = btn
    adv_body.pack_start(panel.period_day_row1, False, False, 0)

    panel.period_day_row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
    panel.period_day_row2.set_homogeneous(True)
    for wd in (3, 4, 5, 6):
        btn = Gtk.Button()
        btn.connect("clicked", lambda _b, w=wd: panel._select_period_start_day(w))
        panel.period_day_row2.pack_start(btn, True, True, 0)
        panel._period_day_buttons[wd] = btn
    adv_body.pack_start(panel.period_day_row2, False, False, 0)

    adv_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    adv_actions.set_homogeneous(True)
    panel.relink_btn = Gtk.Button()
    panel.relink_btn.get_style_context().add_class("xattendo-btn")
    panel.relink_btn.connect("clicked", panel._on_web_login_clicked)
    panel.clear_cookies_btn = Gtk.Button()
    panel.clear_cookies_btn.get_style_context().add_class("xattendo-btn")
    panel.clear_cookies_btn.get_style_context().add_class("xattendo-btn-danger")
    panel.clear_cookies_btn.get_style_context().add_class("xattendo-btn-danger-text")
    panel.clear_cookies_btn.connect("clicked", panel._on_clear_cookies_clicked)
    adv_actions.pack_start(panel.relink_btn, True, True, 0)
    adv_actions.pack_start(panel.clear_cookies_btn, True, True, 0)
    adv_body.pack_start(adv_actions, False, False, 2)

    (
        acc_adv_wrap,
        panel.acc_adv_btn,
        panel.acc_adv_title_lbl,
        panel.acc_adv_summary_lbl,
        panel.acc_adv_chev_lbl,
        panel.acc_adv_revealer,
    ) = panel._build_disclosure_row(adv_body)
    sync_body.pack_start(acc_adv_wrap, False, False, 0)

    (
        acc_sync_wrap,
        panel.acc_sync_btn,
        panel.acc_sync_title_lbl,
        panel.acc_sync_summary_lbl,
        panel.acc_sync_chev_lbl,
        panel.acc_sync_revealer,
    ) = panel._build_disclosure_row(sync_body)
    box.pack_start(acc_sync_wrap, False, False, 0)
    return box


def refresh_acc_sync_summary(panel) -> None:
    lang = panel._lang()
    raw_id = panel.refresh_combo.get_active_id() or str(DEFAULT_REFRESH_INTERVAL)
    try:
        sec = int(raw_id)
    except ValueError:
        sec = DEFAULT_REFRESH_INTERVAL
    if sec < 60:
        panel.acc_sync_summary_lbl.set_text(tr(lang, "sync_summary_sec", sec=sec))
    else:
        panel.acc_sync_summary_lbl.set_text(
            tr(lang, "sync_summary_min", min=max(1, sec // 60))
        )


def select_browser(panel, browser: str) -> None:
    panel._draft_browser = browser
    for b, btn in panel._browser_buttons.items():
        ctx = btn.get_style_context()
        ctx.remove_class("xattendo-btn")
        ctx.remove_class("xattendo-btn-primary")
        ctx.add_class("xattendo-btn-primary" if b == browser else "xattendo-btn")


def update_linked_status(panel, linked: Optional[LinkedAccountsState]) -> None:
    panel._linked_state = linked
    lang = panel._lang()
    intra_ok = bool(linked and linked.intra_linked)
    att_ok = bool(linked and linked.attendo_linked)

    for widgets, ok in (
        ((panel.intra_dot_lbl, panel.intra_status_lbl), intra_ok),
        ((panel.attendo_dot_lbl, panel.attendo_status_lbl), att_ok),
    ):
        for w in widgets:
            ctx = w.get_style_context()
            if ok:
                ctx.add_class("linked")
            else:
                ctx.remove_class("linked")

    panel.intra_status_lbl.set_text(
        tr(lang, "linked_badge" if intra_ok else "not_linked_badge")
    )
    panel.attendo_status_lbl.set_text(
        tr(lang, "linked_badge" if att_ok else "not_linked_badge")
    )

    if linked is None or not linked.fetched_at:
        panel.acc_synced_lbl.set_text(tr(lang, "not_synced_yet"))
        panel._refresh_goals_ui()
        return
    age = max(0, int(time.time() - linked.fetched_at))
    if age < 60:
        panel.acc_synced_lbl.set_text(tr(lang, "synced_just_now"))
    elif age < 3600:
        panel.acc_synced_lbl.set_text(tr(lang, "synced_min_ago", mins=age // 60))
    else:
        panel.acc_synced_lbl.set_text(tr(lang, "synced_hr_ago", hours=age // 3600))
    panel._refresh_goals_ui()


def on_web_login_clicked(panel, _btn: Gtk.Button) -> None:
    if panel.on_open_web_login is not None:
        panel.on_open_web_login("both")
    else:
        panel.on_open_url(ATTENDO_LOGIN_URL)


def on_clear_cookies_clicked(panel, _btn: Gtk.Button) -> None:
    panel.config_service.config.browser_preference = panel._draft_browser
    panel.acc_synced_lbl.set_text(tr(panel._lang(), "clearing_cookies_status"))
    if panel.on_clear_cookies_and_sync is not None:
        panel.on_clear_cookies_and_sync()


def on_recalibrate_clicked(panel, _btn: Gtk.Button) -> None:
    panel.acc_synced_lbl.set_text(tr(panel._lang(), "recalibrate_pending_status"))
    if panel.on_request_recalibration is not None:
        panel.on_request_recalibration()
    if panel.on_close_panel is not None:
        panel.on_close_panel()
