"""Desktop notifications and browser URL launcher service."""

import os
import shutil
import subprocess
import threading
import webbrowser

import gi

gi.require_version("Notify", "0.7")
from gi.repository import Gio, Notify

from xattendo_widget.constants import APP_NAME


class SystemService:
    def __init__(self) -> None:
        Notify.init(APP_NAME)

    def notify(
        self,
        title: str,
        body: str,
        enabled: bool = True,
        icon: str = "appointment-soon",
    ) -> None:
        if not enabled:
            return
        try:
            notification = Notify.Notification.new(title, body, icon)
            notification.show()
        except Exception:
            pass

    @staticmethod
    def open_url(url: str) -> None:
        target = (url or "").strip()
        if not target:
            return
        try:
            if Gio.AppInfo.launch_default_for_uri(target, None):
                return
        except Exception:
            pass

        candidates = []
        gio_bin = (
            "/usr/bin/gio"
            if os.access("/usr/bin/gio", os.X_OK)
            else shutil.which("gio")
        )
        if gio_bin:
            candidates.append([gio_bin, "open", target])
        if os.access("/usr/bin/xdg-open", os.X_OK):
            candidates.append(["/usr/bin/xdg-open", target])
        xdg = shutil.which("xdg-open")
        if xdg and xdg != "/usr/bin/xdg-open":
            candidates.append([xdg, target])

        for cmd in candidates:
            try:
                subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return
            except Exception:
                continue

        try:
            threading.Thread(
                target=webbrowser.open, args=(target,), daemon=True
            ).start()
        except Exception:
            pass
