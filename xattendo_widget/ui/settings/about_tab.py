"""About tab builder, update check flow, and app lifecycle actions for SettingsPanel."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango

from xattendo_widget import __version__
from xattendo_widget.constants import (
    AUTHOR_AVATAR_PATH,
    AUTHOR_GITHUB_HANDLE,
    AUTHOR_NAME,
    GITHUB_REPO_SLUG,
    GITHUB_REPO_URL,
)
from xattendo_widget.i18n import tr
from xattendo_widget.ui.ring_widget import CircularAvatar, HeaderIcon


def build_about_tab(panel) -> Gtk.Widget:
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    page.set_border_width(14)

    # 1. VERSION card
    upd_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    upd_card.get_style_context().add_class("xattendo-section")
    panel.version_sec_lbl = Gtk.Label(xalign=0)
    panel.version_sec_lbl.get_style_context().add_class("xattendo-section-title")
    upd_card.pack_start(panel.version_sec_lbl, False, False, 0)

    upd_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.update_status_lbl = Gtk.Label(xalign=0)
    panel.update_status_lbl.get_style_context().add_class("xattendo-field-label")
    panel.update_btn = Gtk.Button()
    panel.update_btn.get_style_context().add_class("xattendo-btn")
    panel.update_btn.connect("clicked", panel._on_update_clicked)
    upd_row.pack_start(panel.update_status_lbl, True, True, 0)
    upd_row.pack_end(panel.update_btn, False, False, 0)
    upd_card.pack_start(upd_row, False, False, 0)
    page.pack_start(upd_card, False, False, 0)

    # 2. CREATOR card
    panel.author_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    panel.author_card.get_style_context().add_class("xattendo-author-card")
    panel.creator_sec_lbl = Gtk.Label(xalign=0)
    panel.creator_sec_lbl.get_style_context().add_class("xattendo-section-title")
    panel.author_card.pack_start(panel.creator_sec_lbl, False, False, 0)

    c_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    panel.author_avatar = CircularAvatar(
        AUTHOR_AVATAR_PATH, size=38, fallback_initials="AE"
    )
    c_row.pack_start(panel.author_avatar, False, False, 0)

    info_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    info_col.set_valign(Gtk.Align.CENTER)
    top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
    panel.author_name_lbl = Gtk.Label(label=AUTHOR_NAME, xalign=0)
    panel.author_name_lbl.get_style_context().add_class("xattendo-author-name")
    panel.author_role_badge = Gtk.Label()
    panel.author_role_badge.set_valign(Gtk.Align.CENTER)
    panel.author_role_badge.get_style_context().add_class("xattendo-author-badge")
    top_row.pack_start(panel.author_name_lbl, False, False, 0)
    top_row.pack_start(panel.author_role_badge, False, False, 0)
    info_col.pack_start(top_row, False, False, 0)

    panel.author_sub_lbl = Gtk.Label(
        label=f"@{AUTHOR_GITHUB_HANDLE} · {GITHUB_REPO_SLUG}", xalign=0
    )
    panel.author_sub_lbl.set_ellipsize(Pango.EllipsizeMode.END)
    panel.author_sub_lbl.get_style_context().add_class("xattendo-author-sub")
    info_col.pack_start(panel.author_sub_lbl, False, False, 0)
    c_row.pack_start(info_col, True, True, 0)

    panel.author_github_btn = Gtk.Button()
    panel.author_github_btn.set_valign(Gtk.Align.CENTER)
    panel.author_github_btn.set_tooltip_text(GITHUB_REPO_URL)
    panel.author_github_btn.get_style_context().add_class("xattendo-github-btn")
    btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    btn_box.pack_start(HeaderIcon("external_link", size=13), False, False, 0)
    panel.author_github_lbl = Gtk.Label()
    btn_box.pack_start(panel.author_github_lbl, False, False, 0)
    panel.author_github_btn.add(btn_box)
    panel.author_github_btn.connect(
        "clicked", lambda *_: panel.on_open_url(GITHUB_REPO_URL)
    )
    c_row.pack_end(panel.author_github_btn, False, False, 0)
    panel.author_card.pack_start(c_row, False, False, 0)
    page.pack_start(panel.author_card, False, False, 0)

    # 3. APP card (collapsed Maintenance disclosure)
    app_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    app_card.get_style_context().add_class("xattendo-section")
    panel.app_sec_lbl = Gtk.Label(xalign=0)
    panel.app_sec_lbl.get_style_context().add_class("xattendo-section-title")
    app_card.pack_start(panel.app_sec_lbl, False, False, 0)

    maint_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    row1.set_homogeneous(True)
    panel.guide_btn = Gtk.Button()
    panel.guide_btn.get_style_context().add_class("xattendo-btn")
    panel.guide_btn.connect("clicked", panel._on_guide_clicked)
    panel.reset_pos_btn = Gtk.Button()
    panel.reset_pos_btn.get_style_context().add_class("xattendo-btn")
    panel.reset_pos_btn.connect("clicked", lambda *_: panel.on_reset_position())
    row1.pack_start(panel.guide_btn, True, True, 0)
    row1.pack_start(panel.reset_pos_btn, True, True, 0)
    maint_body.pack_start(row1, False, False, 0)

    row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    row2.set_homogeneous(True)
    panel.reload_app_btn = Gtk.Button()
    panel.reload_app_btn.get_style_context().add_class("xattendo-btn")
    panel.reload_app_btn.connect("clicked", panel._on_reload_clicked)
    panel.quit_app_btn = Gtk.Button()
    panel.quit_app_btn.get_style_context().add_class("xattendo-btn")
    panel.quit_app_btn.get_style_context().add_class("xattendo-btn-danger")
    panel.quit_app_btn.connect("clicked", panel._on_quit_clicked)
    row2.pack_start(panel.reload_app_btn, True, True, 0)
    row2.pack_start(panel.quit_app_btn, True, True, 0)
    maint_body.pack_start(row2, False, False, 0)

    (
        maint_wrap,
        panel.about_maint_btn,
        panel.about_maint_title_lbl,
        panel.about_maint_summary_lbl,
        panel.about_maint_chev_lbl,
        panel.about_maint_revealer,
    ) = panel._build_disclosure_row(maint_body)
    app_card.pack_start(maint_wrap, False, False, 0)
    page.pack_start(app_card, False, False, 0)

    return page


def on_reload_clicked(panel, _btn: Gtk.Button) -> None:
    if panel.on_hide_host is not None:
        panel.on_hide_host()
    if panel.on_reload_app:
        panel.on_reload_app()


def on_quit_clicked(panel, _btn: Gtk.Button) -> None:
    if panel.on_hide_host is not None:
        panel.on_hide_host()
    if panel.on_quit_app:
        panel.on_quit_app()
    else:
        Gtk.main_quit()


def on_update_clicked(panel, _btn: Gtk.Button) -> None:
    lang = panel._lang()
    if panel._pending_update_url:
        panel.update_btn.set_sensitive(False)
        panel.update_status_lbl.set_text(tr(lang, "downloading_update"))
        panel.update_service.download_and_apply_async(
            panel._pending_update_url,
            lambda ok, msg: GLib.idle_add(on_update_applied, panel, ok, msg),
        )
        return

    panel.update_btn.set_sensitive(False)
    panel.update_status_lbl.set_text(tr(lang, "checking_updates"))
    panel.update_service.check_async(
        lambda ver, url, err: GLib.idle_add(on_update_checked, panel, ver, url, err)
    )


def on_update_checked(panel, version, url, error) -> bool:
    lang = panel._lang()
    panel.update_btn.set_sensitive(True)
    if error:
        panel.update_status_lbl.set_text(f"v{__version__} • {error}")
    elif version and url:
        panel._pending_update_url = url
        panel._pending_update_ver = version
        panel.update_status_lbl.set_text(
            tr(lang, "update_available_lbl", version=version)
        )
        panel.update_btn.set_label(tr(lang, "install_version", version=version))
        panel.update_btn.get_style_context().add_class("xattendo-btn-primary")
    else:
        panel.update_status_lbl.set_text(tr(lang, "up_to_date", version=__version__))
    return False


def on_update_applied(panel, ok: bool, msg: str) -> bool:
    lang = panel._lang()
    if ok:
        panel.update_status_lbl.set_text(tr(lang, "updated_restarting"))
        GLib.timeout_add(400, panel.update_service.restart_installed)
    else:
        panel.update_btn.set_sensitive(True)
        panel.update_status_lbl.set_text(tr(lang, "update_failed", msg=msg))
    return False


def set_available_update(panel, version: str, url: str) -> None:
    panel._pending_update_ver = version
    panel._pending_update_url = url
    lang = panel._lang()
    panel.update_status_lbl.set_text(tr(lang, "update_available_lbl", version=version))
    panel.update_btn.set_label(tr(lang, "install_version", version=version))
    panel.update_btn.get_style_context().add_class("xattendo-btn-primary")
