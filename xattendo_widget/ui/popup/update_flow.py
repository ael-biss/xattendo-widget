"""In-home update banner, forced update screen, and apply/restart flow for PopupWindow."""

from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from xattendo_widget import __version__
from xattendo_widget.i18n import tr
from xattendo_widget.services.update_service import UpdateInfo


def set_pending_update(popup, info: Optional[UpdateInfo]) -> None:
    popup._pending_update = info
    mandatory = bool(info and info.mandatory)
    for btn in (popup.nav_overview_btn, popup.nav_settings_btn):
        btn.set_sensitive(not mandatory)

    if info is None:
        popup.update_banner_box.hide()
        if popup._active_page == "update":
            popup._switch_page("overview")
        return

    lang = popup._lang()
    ver = info.version.lstrip("vV")
    if mandatory:
        popup.update_banner_box.hide()
        popup.update_req_ver_pill.set_text(f"v{__version__} → v{ver}")
        if info.notes:
            popup.update_notes_lbl.set_text(info.notes)
            popup.update_notes_lbl.show()
        else:
            popup.update_notes_lbl.hide()
        if not popup._updating:
            popup.force_update_btn.set_label(
                tr(lang, "update_now_btn", version=f"v{ver}")
            )
            popup.force_update_btn.set_sensitive(True)
        popup._active_page = "update"
        update_page = popup.stack.get_child_by_name("update")
        if update_page is not None:
            update_page.show_all()
        popup.stack.set_visible_child_name("update")
        popup._update_nav_buttons()
    else:
        popup.update_banner_lbl.set_text(
            tr(lang, "update_banner_text", version=f"v{ver}")
        )
        popup.update_banner_btn.set_label(tr(lang, "update_banner_btn"))
        popup.update_banner_box.show()
        popup.update_banner_box.show_all()
        if popup._active_page == "update":
            popup._switch_page("overview")


def start_update(popup) -> None:
    if popup._updating or popup._pending_update is None:
        return
    lang = popup._lang()
    info = popup._pending_update
    ver = info.version.lstrip("vV")

    if info.download_url.startswith("simulate://"):
        popup.update_err_lbl.get_style_context().remove_class("xattendo-update-error")
        popup.update_err_lbl.get_style_context().add_class("xattendo-stat-green")
        popup.update_err_lbl.set_text(
            tr(lang, "update_simulated_ok", version=f"v{ver}")
        )
        popup.update_err_lbl.show()
        return

    if popup.update_service is None:
        return

    popup._updating = True
    popup.force_update_btn.set_sensitive(False)
    popup.update_banner_btn.set_sensitive(False)
    popup.update_err_lbl.get_style_context().remove_class("xattendo-stat-green")
    popup.update_err_lbl.get_style_context().add_class("xattendo-update-error")
    popup.update_err_lbl.set_text(tr(lang, "downloading_update"))
    popup.update_err_lbl.show()

    popup.update_service.download_and_apply_async(
        info.download_url,
        lambda ok, msg: GLib.idle_add(
            lambda ok, err: on_update_applied(popup, ok, err), ok, msg
        ),
    )


def on_update_applied(popup, ok: bool, msg: str) -> bool:
    lang = popup._lang()
    popup._updating = False
    if ok:
        popup.update_err_lbl.get_style_context().remove_class("xattendo-update-error")
        popup.update_err_lbl.get_style_context().add_class("xattendo-stat-green")
        popup.update_err_lbl.set_text(tr(lang, "updated_restarting"))
        popup.update_err_lbl.show()
        GLib.timeout_add(400, lambda: trigger_restart(popup))
    else:
        ver = (
            popup._pending_update.version.lstrip("vV") if popup._pending_update else ""
        )
        popup.force_update_btn.set_label(
            tr(lang, "update_retry_btn", version=f"v{ver}")
        )
        popup.force_update_btn.set_sensitive(True)
        popup.update_banner_btn.set_sensitive(True)
        popup.update_err_lbl.set_text(tr(lang, "update_failed", msg=msg))
        popup.update_err_lbl.show()
    return False


def trigger_restart(popup) -> bool:
    if popup.on_restart_after_update:
        popup.on_restart_after_update()
    elif popup.update_service:
        popup.update_service.restart_installed()
    return False
