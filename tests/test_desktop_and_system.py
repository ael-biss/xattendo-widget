"""Unit tests for desktop entry generation, launch resolution, and system URL opening."""

import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from xattendo_widget.constants import (
    APPLICATIONS_DIR,
    DEFAULT_ICON_PATH,
    DESKTOP_APP_ID,
    DESKTOP_ENTRY_FILE,
)
from xattendo_widget.services.desktop_entry import (
    build_desktop_entry,
    ensure_desktop_entry,
    quote_desktop_exec_arg,
    resolve_launch_command,
)
from xattendo_widget.services.system_service import SystemService


class TestDesktopAndSystem(unittest.TestCase):
    def test_system_service_open_url_prefers_gio_and_falls_back(self):
        try:
            from xattendo_widget.services.system_service import SystemService
        except ImportError:
            self.skipTest("PyGObject (gi) not installed")
        url = "https://github.com/ael-biss/xattendo-widget"
        with patch(
            "xattendo_widget.services.system_service.Gio.AppInfo.launch_default_for_uri",
            return_value=True,
        ) as mock_gio, patch(
            "xattendo_widget.services.system_service.webbrowser.open"
        ) as mock_wb, patch(
            "xattendo_widget.services.system_service.subprocess.Popen"
        ) as mock_popen:
            SystemService.open_url(url)
            mock_gio.assert_called_once_with(url, None)
            mock_wb.assert_not_called()
            mock_popen.assert_not_called()

        with patch(
            "xattendo_widget.services.system_service.Gio.AppInfo.launch_default_for_uri",
            side_effect=RuntimeError("no dbus"),
        ), patch(
            "xattendo_widget.services.system_service.os.access",
            side_effect=lambda p, m: p == "/usr/bin/gio",
        ), patch(
            "xattendo_widget.services.system_service.shutil.which",
            return_value="/usr/bin/gio",
        ), patch(
            "xattendo_widget.services.system_service.subprocess.Popen"
        ) as mock_popen:
            SystemService.open_url(url)
            mock_popen.assert_called_once()
            self.assertEqual(mock_popen.call_args[0][0], ["/usr/bin/gio", "open", url])

    def test_desktop_entry_constants_and_quoting(self):
        self.assertEqual(DESKTOP_APP_ID, "xattendo-desktop-widget")
        self.assertEqual(
            APPLICATIONS_DIR, os.path.expanduser("~/.local/share/applications")
        )
        self.assertEqual(
            DESKTOP_ENTRY_FILE,
            os.path.join(APPLICATIONS_DIR, "xattendo-desktop-widget.desktop"),
        )

        self.assertEqual(quote_desktop_exec_arg("/usr/bin/python3"), "/usr/bin/python3")
        self.assertEqual(
            quote_desktop_exec_arg("/home/user/my app/run.py"),
            '"/home/user/my app/run.py"',
        )
        self.assertNotIn("'", quote_desktop_exec_arg("/home/user/my app/run.py"))
        self.assertEqual(quote_desktop_exec_arg(""), '""')
        self.assertEqual(quote_desktop_exec_arg("/path/100%/bin"), "/path/100%%/bin")
        self.assertEqual(
            quote_desktop_exec_arg('/path/with "q"/$var/`cmd`/\\s'),
            '"/path/with \\"q\\"/\\$var/\\`cmd\\`/\\\\s"',
        )
        self.assertEqual(
            quote_desktop_exec_arg("/path/it's & ok"), '"/path/it\'s & ok"'
        )

    def test_resolve_launch_command_bundle_source_and_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Executable standalone .pyz bundle (with spaces in path)
            bundle_dir = os.path.join(tmp, "my apps")
            os.makedirs(bundle_dir)
            bundle_path = os.path.join(bundle_dir, "xattendo widget.pyz")
            with zipfile.ZipFile(bundle_path, "w") as zf:
                zf.writestr("__main__.pyc", b"test")
            os.chmod(bundle_path, 0o755)
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=os.path.join(tmp, "missing"),
                    repo_dir=bundle_path,
                    argv0=bundle_path,
                    python_executable="/usr/bin/python3",
                ),
                f'"{bundle_path}"',
            )

            # 2. Non-executable .pyz bundle falls back to python3 <bundle>
            os.chmod(bundle_path, 0o644)
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=os.path.join(tmp, "missing"),
                    repo_dir=bundle_path,
                    argv0=bundle_path,
                    python_executable="/usr/bin/python3",
                ),
                f'/usr/bin/python3 "{bundle_path}"',
            )

            # 3. Installed binary matched via argv0
            bin_path = os.path.join(tmp, "xattendo-widget")
            with open(bin_path, "w", encoding="utf-8") as f:
                f.write("#!/usr/bin/env python3\n")
            os.chmod(bin_path, 0o755)
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=bin_path,
                    repo_dir=os.path.join(tmp, "src"),
                    argv0=bin_path,
                    python_executable="/usr/bin/python3",
                ),
                bin_path,
            )

            # 4. Source checkout with spaces
            src_dir = os.path.join(tmp, "source checkout")
            os.makedirs(src_dir)
            run_py = os.path.join(src_dir, "run.py")
            with open(run_py, "w", encoding="utf-8") as f:
                f.write("#!/usr/bin/env python3\n")
            self.assertEqual(
                resolve_launch_command(
                    install_bin_path=os.path.join(tmp, "missing"),
                    repo_dir=src_dir,
                    argv0=run_py,
                    python_executable="/usr/bin/python3",
                ),
                f'/usr/bin/python3 "{run_py}"',
            )

    def test_build_desktop_entry_and_validate(self):
        content = build_desktop_entry(
            "/home/user/.local/bin/xattendo-widget",
            "/home/user/.local/share/xattendo-widget/assets/xattendo.svg",
        )
        for expected in (
            "[Desktop Entry]",
            "Type=Application",
            "Version=1.0",
            "Name=Xattendo Desktop Widget",
            "Name[fr]=",
            "Name[ar]=",
            "GenericName=",
            "Comment=",
            "Exec=/home/user/.local/bin/xattendo-widget",
            "Icon=/home/user/.local/share/xattendo-widget/assets/xattendo.svg",
            "Terminal=false",
            "Categories=Utility;Clock;",
            "Keywords=xattendo;",
            "StartupNotify=false",
        ):
            self.assertIn(expected, content)

        fallback = build_desktop_entry("/usr/bin/xattendo-widget", "")
        self.assertIn("Icon=appointment-soon", fallback)

        # Verify install.sh template matches build_desktop_entry output
        install_sh_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "install.sh"
        )
        with open(install_sh_path, "r", encoding="utf-8") as f:
            install_sh = f.read()
        self.assertIn('APP_DIR="$HOME/.local/share/applications"', install_sh)
        self.assertIn("update-desktop-database", install_sh)

        validator = shutil.which("desktop-file-validate")
        if validator:
            with tempfile.TemporaryDirectory() as tmp:
                desktop_path = os.path.join(tmp, f"{DESKTOP_APP_ID}.desktop")
                with open(desktop_path, "w", encoding="utf-8") as f:
                    f.write(content)
                res = subprocess.run(
                    [validator, desktop_path],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

    def test_ensure_desktop_entry_atomic_noop_and_resilient(self):
        with tempfile.TemporaryDirectory() as tmp:
            apps_dir = os.path.join(tmp, "applications")
            desktop_path = os.path.join(apps_dir, f"{DESKTOP_APP_ID}.desktop")

            with patch(
                "xattendo_widget.services.desktop_entry.shutil.which",
                return_value="/usr/bin/update-desktop-database",
            ), patch(
                "xattendo_widget.services.desktop_entry.subprocess.run"
            ) as mock_run:
                changed = ensure_desktop_entry(
                    desktop_file=desktop_path,
                    exec_cmd="/usr/bin/python3 /opt/xattendo/run.py",
                    icon_path=DEFAULT_ICON_PATH,
                )
                self.assertTrue(changed)
                self.assertTrue(os.path.isfile(desktop_path))
                self.assertEqual(stat.S_IMODE(os.stat(desktop_path).st_mode), 0o644)
                self.assertEqual(os.listdir(apps_dir), [f"{DESKTOP_APP_ID}.desktop"])
                mock_run.assert_called_once()

                # Second call with identical inputs is a no-op
                stat_before = os.stat(desktop_path)
                mock_run.reset_mock()
                changed_again = ensure_desktop_entry(
                    desktop_file=desktop_path,
                    exec_cmd="/usr/bin/python3 /opt/xattendo/run.py",
                    icon_path=DEFAULT_ICON_PATH,
                )
                self.assertFalse(changed_again)
                stat_after = os.stat(desktop_path)
                self.assertEqual(stat_before.st_ino, stat_after.st_ino)
                self.assertEqual(stat_before.st_mtime_ns, stat_after.st_mtime_ns)
                mock_run.assert_not_called()

                # Changed exec_cmd rewrites atomically
                changed_update = ensure_desktop_entry(
                    desktop_file=desktop_path,
                    exec_cmd="/home/user/.local/bin/xattendo-widget",
                    icon_path=DEFAULT_ICON_PATH,
                )
                self.assertTrue(changed_update)
                mock_run.assert_called_once()

            # Missing update-desktop-database succeeds quietly
            with patch(
                "xattendo_widget.services.desktop_entry.shutil.which", return_value=None
            ), patch(
                "xattendo_widget.services.desktop_entry.subprocess.run"
            ) as mock_run:
                self.assertTrue(
                    ensure_desktop_entry(
                        desktop_file=desktop_path,
                        exec_cmd="/usr/bin/other-cmd",
                        icon_path=DEFAULT_ICON_PATH,
                    )
                )
                mock_run.assert_not_called()

            # Exceptions are swallowed and never block startup/shutdown
            with patch(
                "xattendo_widget.services.desktop_entry.os.makedirs",
                side_effect=PermissionError("read-only"),
            ):
                self.assertFalse(
                    ensure_desktop_entry(
                        desktop_file=os.path.join(
                            tmp, "blocked", f"{DESKTOP_APP_ID}.desktop"
                        ),
                        exec_cmd="/usr/bin/cmd",
                        icon_path=DEFAULT_ICON_PATH,
                    )
                )

    def test_desktop_entry_lifecycle_hooks_skip_simulate(self):
        try:
            import run
            from xattendo_widget.ui.pill_window import PillWindow
        except ImportError:
            self.skipTest("PyGObject (gi) not installed")

        with patch("run.ensure_desktop_entry") as mock_ensure, patch(
            "run.ConfigService"
        ), patch("run.SessionTracker"), patch("run.AccountLinker"), patch(
            "run.SystemService"
        ), patch(
            "run.UpdateService"
        ), patch(
            "run.PillWindow"
        ):
            run.AppController(simulate=None)
            mock_ensure.assert_called_once_with()

            mock_ensure.reset_mock()
            run.AppController(simulate="active")
            mock_ensure.assert_not_called()

        class _DummyPill:
            def __init__(self, simulate):
                self.simulate = simulate

        with patch(
            "xattendo_widget.ui.pill.window.ensure_desktop_entry"
        ) as mock_ensure, patch(
            "xattendo_widget.ui.pill.window.Gtk.main_quit"
        ) as mock_quit:
            PillWindow.quit_app(_DummyPill(simulate=None))
            mock_ensure.assert_called_once_with()
            mock_quit.assert_called_once_with()

            mock_ensure.reset_mock()
            mock_quit.reset_mock()
            PillWindow.quit_app(_DummyPill(simulate="done"))
            mock_ensure.assert_not_called()
            mock_quit.assert_called_once_with()
