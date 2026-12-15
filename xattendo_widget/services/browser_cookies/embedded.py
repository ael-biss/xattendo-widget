"""Embedded WebKit cookie database helpers."""

from http.cookiejar import CookieJar
from pathlib import Path
import shutil
from typing import List, Optional

from xattendo_widget.constants import DATA_DIR
from xattendo_widget.services.browser_cookies.firefox import read_moz_cookies_file

EMBEDDED_WEB_COOKIE_DB = Path(DATA_DIR) / "web_cookies.sqlite"


def read_embedded_attendo_tokens(
    db_path: Optional[Path] = None, default_db: Optional[Path] = None
) -> List[str]:
    """Return unexpired Attendo student_token values from the built-in WebKit cookie DB."""
    cookies = read_moz_cookies_file(
        db_path or default_db or EMBEDDED_WEB_COOKIE_DB, ("attendo.1337.ma",)
    )
    tokens: List[str] = []
    for c in sorted(cookies, key=lambda x: x.expires or float("inf"), reverse=True):
        if c.name == "student_token" and c.value and c.value not in tokens:
            tokens.append(c.value)
    return tokens


def read_embedded_intra_cookie_jar(
    db_path: Optional[Path] = None, default_db: Optional[Path] = None
) -> Optional[CookieJar]:
    """Return a CookieJar of unexpired 42.fr cookies from the built-in WebKit cookie DB."""
    cookies = read_moz_cookies_file(
        db_path or default_db or EMBEDDED_WEB_COOKIE_DB, ("42.fr",)
    )
    if not cookies:
        return None
    jar = CookieJar()
    for c in cookies:
        jar.set_cookie(c)
    return jar if len(jar) else None


def clear_embedded_web_cookies(
    db_path: Optional[Path] = None, default_db: Optional[Path] = None
) -> None:
    """Delete the built-in WebKit cookie DB (and sidecar caches when using the default DATA_DIR)."""
    target_db = db_path or default_db or EMBEDDED_WEB_COOKIE_DB
    for p in (
        target_db,
        target_db.with_name(f"{target_db.name}-wal"),
        target_db.with_name(f"{target_db.name}-shm"),
    ):
        try:
            p.unlink()
        except OSError:
            pass

    if db_path is not None:
        return

    data_root = Path(DATA_DIR)
    for rel_file in (
        "hsts-storage.sqlite",
        "hsts-storage.sqlite-wal",
        "hsts-storage.sqlite-shm",
    ):
        try:
            (data_root / rel_file).unlink()
        except OSError:
            pass

    for folder in (
        data_root / "localstorage",
        data_root / "storage",
        Path.home() / ".cache/xattendo-widget/WebKitCache",
        Path.home() / ".cache/xattendo-widget/CacheStorage",
    ):
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)
