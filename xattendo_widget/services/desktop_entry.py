"""Pure-Python FreeDesktop .desktop application launcher service."""

import os
import shutil
import subprocess
import sys
import zipfile
from typing import Optional

from xattendo_widget.constants import (
    APP_NAME,
    DEFAULT_ICON_PATH,
    DESKTOP_ENTRY_FILE,
    INSTALL_BIN_PATH,
    REPO_DIR,
)
from xattendo_widget.i18n import STRINGS

_EXEC_RESERVED_CHARS = frozenset(" \t\n\"'\\><~|&;$*?#()`")


def quote_desktop_exec_arg(arg: str) -> str:
    """Quote and escape an Exec argument per the FreeDesktop Desktop Entry spec."""
    escaped = arg.replace("%", "%%")
    if escaped == "" or any(ch in _EXEC_RESERVED_CHARS for ch in escaped):
        escaped = (
            escaped.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("$", "\\$")
            .replace("`", "\\`")
        )
        return f'"{escaped}"'
    return escaped


def resolve_launch_command(
    *,
    install_bin_path: str = INSTALL_BIN_PATH,
    repo_dir: str = REPO_DIR,
    argv0: Optional[str] = None,
    python_executable: Optional[str] = None,
) -> str:
    """Resolve the Exec command for the current standalone bundle or source checkout."""
    effective_argv0 = argv0 if argv0 is not None else (sys.argv[0] if sys.argv else "")
    py_exec = (
        python_executable
        if python_executable is not None
        else (sys.executable or shutil.which("python3") or "python3")
    )

    if os.path.isfile(repo_dir) and zipfile.is_zipfile(repo_dir):
        bundle_path = os.path.abspath(repo_dir)
        if os.access(bundle_path, os.X_OK):
            return quote_desktop_exec_arg(bundle_path)
        return (
            f"{quote_desktop_exec_arg(py_exec)} {quote_desktop_exec_arg(bundle_path)}"
        )

    if (
        effective_argv0
        and os.path.isfile(install_bin_path)
        and os.access(install_bin_path, os.X_OK)
        and os.path.exists(effective_argv0)
        and os.path.realpath(effective_argv0) == os.path.realpath(install_bin_path)
    ):
        return quote_desktop_exec_arg(os.path.abspath(install_bin_path))

    run_py = os.path.join(os.path.abspath(repo_dir), "run.py")
    if os.path.isfile(run_py):
        return f"{quote_desktop_exec_arg(py_exec)} {quote_desktop_exec_arg(run_py)}"

    if os.path.isfile(install_bin_path) and os.access(install_bin_path, os.X_OK):
        return quote_desktop_exec_arg(os.path.abspath(install_bin_path))

    if effective_argv0:
        return f"{quote_desktop_exec_arg(py_exec)} {quote_desktop_exec_arg(os.path.abspath(effective_argv0))}"

    return quote_desktop_exec_arg(os.path.abspath(install_bin_path))


def build_desktop_entry(exec_cmd: str, icon_path: str = DEFAULT_ICON_PATH) -> str:
    """Build a valid FreeDesktop [Desktop Entry] file for the application launcher."""
    name_en = APP_NAME
    name_fr = STRINGS.get("fr", {}).get("app_name", name_en)
    name_ar = STRINGS.get("ar", {}).get("app_name", name_en)
    icon_value = (icon_path or "").strip() or "appointment-soon"

    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.0",
        f"Name={name_en}",
        f"Name[fr]={name_fr}",
        f"Name[ar]={name_ar}",
        "GenericName=Attendance & Logtime Widget",
        "GenericName[fr]=Widget de présence et de logtime",
        "GenericName[ar]=ودجت الحضور وساعات التواجد",
        "Comment=1337 Campus Attendance & 42 Logtime Desktop Widget",
        "Comment[fr]=Widget de suivi de présence 1337 et de logtime 42",
        "Comment[ar]=ودجت سطح المكتب لتتبع حضور 1337 وساعات 42",
        f"Exec={exec_cmd}",
        f"Icon={icon_value}",
        "Terminal=false",
        "Categories=Utility;Clock;",
        "Keywords=xattendo;attendo;logtime;42;1337;attendance;clock;timer;widget;",
        "StartupNotify=false",
    ]
    return "\n".join(lines) + "\n"


def _refresh_desktop_database(apps_dir: str) -> None:
    """Quietly refresh the desktop entry cache when update-desktop-database is available."""
    try:
        updater = shutil.which("update-desktop-database")
        if not updater:
            return
        subprocess.run(
            [updater, apps_dir],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
    except Exception:
        pass


def ensure_desktop_entry(
    *,
    desktop_file: str = DESKTOP_ENTRY_FILE,
    exec_cmd: Optional[str] = None,
    icon_path: Optional[str] = None,
    refresh_database: bool = True,
) -> bool:
    """Ensure the .desktop launcher exists and is up to date; return True if written."""
    try:
        resolved_exec = exec_cmd if exec_cmd is not None else resolve_launch_command()
        resolved_icon = icon_path if icon_path is not None else DEFAULT_ICON_PATH
        content = build_desktop_entry(resolved_exec, resolved_icon)

        if os.path.isfile(desktop_file):
            try:
                with open(desktop_file, "r", encoding="utf-8") as f:
                    if f.read() == content:
                        return False
            except Exception:
                pass

        apps_dir = os.path.dirname(os.path.abspath(desktop_file))
        os.makedirs(apps_dir, exist_ok=True)
        tmp_path = f"{desktop_file}.{os.getpid()}.tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(content)
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, desktop_file)
        except Exception:
            try:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
            except Exception:
                pass
            return False

        if refresh_database:
            _refresh_desktop_database(apps_dir)
        return True
    except Exception:
        return False
