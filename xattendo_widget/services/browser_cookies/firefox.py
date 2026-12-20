"""Firefox and Mozilla-based browser cookie extraction."""

import configparser
from http.cookiejar import Cookie
import os
from pathlib import Path
import sqlite3
import time
from typing import Callable, Iterable, List, Optional

from xattendo_widget.services.browser_cookies.sqlite_utils import (
    make_cookie,
    query_sqlite_readonly,
)


def _firefox_profiles() -> List[Path]:
    home = Path.home()
    xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    roots = (
        xdg_cfg / "mozilla/firefox",
        home / ".mozilla/firefox",
        home / "snap/firefox/common/.mozilla/firefox",
        home / ".var/app/org.mozilla.firefox/config/mozilla/firefox",
        home / ".zen",
        home / ".var/app/io.github.zen_browser.zen/.zen",
        home / ".librewolf",
        home / ".var/app/io.gitlab.librewolf-community/.librewolf",
        home / ".floorp",
        home / ".waterfox",
    )
    profiles: List[Path] = []
    for root in roots:
        try:
            ini = root / "profiles.ini"
            if ini.is_file():
                cfg = configparser.ConfigParser()
                try:
                    cfg.read(ini)
                    sections = sorted(
                        (s for s in cfg.sections() if s.startswith("Profile")),
                        key=lambda s: cfg.getboolean(s, "Default", fallback=False),
                        reverse=True,
                    )
                    for sec in sections:
                        val = cfg.get(sec, "Path", fallback="")
                        if not val:
                            continue
                        path = Path(val).expanduser()
                        if cfg.getboolean(sec, "IsRelative", fallback=True):
                            path = root / path
                        if path not in profiles:
                            profiles.append(path)
                except (configparser.Error, OSError):
                    pass
            if root.is_dir():
                for path in root.glob("*.default*"):
                    if path.is_dir() and path not in profiles:
                        profiles.append(path)
        except OSError:
            continue
    return profiles


def read_moz_cookies_file(
    db_path: Path, domain_suffixes: Iterable[str]
) -> List[Cookie]:
    if not db_path.is_file():
        return []
    now = int(time.time())
    suffixes = tuple(domain_suffixes)

    def _q(conn: sqlite3.Connection):
        return conn.execute(
            "SELECT host, path, isSecure, expiry, name, value FROM moz_cookies"
        ).fetchall()

    rows = query_sqlite_readonly(db_path, _q)
    if not rows:
        return []
    found: List[Cookie] = []
    for host, path, is_sec, expiry, name, value in rows:
        clean_host = str(host or "").lstrip(".")
        if not any(clean_host == s or clean_host.endswith("." + s) for s in suffixes):
            continue
        exp = int(expiry) if expiry else None
        if exp is not None and exp <= now:
            continue
        found.append(make_cookie(host, path, is_sec, exp, str(name), str(value or "")))
    return found


def read_firefox_cookies(
    domain_suffixes: Iterable[str],
    profiles_fn: Optional[Callable[[], List[Path]]] = None,
) -> List[Cookie]:
    suffixes = tuple(domain_suffixes)
    found: List[Cookie] = []
    for profile in (profiles_fn or _firefox_profiles)():
        found.extend(read_moz_cookies_file(profile / "cookies.sqlite", suffixes))
    return found
