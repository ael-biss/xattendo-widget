"""Pure-Python browser cookie reader for Firefox, Brave, and Chrome (zero pip dependencies)."""

from http.cookiejar import CookieJar
from pathlib import Path
from typing import List, Optional

from xattendo_widget.services.browser_cookies.chromium import (
    _chromium_cookie_files,
    decrypt_chromium_value,
    derive_chromium_key as _derive_chromium_key,
    read_chromium_cookies,
    read_chromium_cookies_by_profile,
    read_chromium_db_version as _read_chromium_db_version,
)
from xattendo_widget.services.browser_cookies.embedded import (
    EMBEDDED_WEB_COOKIE_DB,
    clear_embedded_web_cookies as _clear_embedded_web_cookies,
    read_embedded_attendo_tokens as _read_embedded_attendo_tokens,
    read_embedded_intra_cookie_jar as _read_embedded_intra_cookie_jar,
)
from xattendo_widget.services.browser_cookies.firefox import (
    _firefox_profiles,
    read_firefox_cookies,
)
from xattendo_widget.services.browser_cookies.sqlite_utils import (
    browser_order as _browser_order,
)


def read_attendo_tokens(browser_pref: str = "auto") -> List[str]:
    """Return unexpired Attendo student_token values across configured browsers."""
    tokens: List[str] = []
    for browser in _browser_order(browser_pref):
        cookies = (
            read_firefox_cookies(("attendo.1337.ma",), profiles_fn=_firefox_profiles)
            if browser == "firefox"
            else read_chromium_cookies(
                browser, ("attendo.1337.ma",), cookie_files_fn=_chromium_cookie_files
            )
        )
        for c in sorted(cookies, key=lambda x: x.expires or float("inf"), reverse=True):
            if c.name == "student_token" and c.value and c.value not in tokens:
                tokens.append(c.value)
    return tokens


def read_intra_cookie_jars(browser_pref: str = "auto") -> List[CookieJar]:
    """Return one CookieJar per browser profile containing unexpired 42 Intra cookies."""
    jars: List[CookieJar] = []
    for browser in _browser_order(browser_pref):
        batches = (
            [read_firefox_cookies(("42.fr",), profiles_fn=_firefox_profiles)]
            if browser == "firefox"
            else read_chromium_cookies_by_profile(
                browser, ("42.fr",), cookie_files_fn=_chromium_cookie_files
            )
        )
        for cookies in batches:
            if cookies:
                jar = CookieJar()
                for c in cookies:
                    jar.set_cookie(c)
                if len(jar):
                    jars.append(jar)
    return jars


def read_embedded_attendo_tokens(db_path: Optional[Path] = None) -> List[str]:
    return _read_embedded_attendo_tokens(
        db_path=db_path, default_db=EMBEDDED_WEB_COOKIE_DB
    )


def read_embedded_intra_cookie_jar(
    db_path: Optional[Path] = None,
) -> Optional[CookieJar]:
    return _read_embedded_intra_cookie_jar(
        db_path=db_path, default_db=EMBEDDED_WEB_COOKIE_DB
    )


def clear_embedded_web_cookies(db_path: Optional[Path] = None) -> None:
    _clear_embedded_web_cookies(db_path=db_path, default_db=EMBEDDED_WEB_COOKIE_DB)


__all__ = [
    "EMBEDDED_WEB_COOKIE_DB",
    "_firefox_profiles",
    "_chromium_cookie_files",
    "_derive_chromium_key",
    "_read_chromium_db_version",
    "_browser_order",
    "decrypt_chromium_value",
    "read_attendo_tokens",
    "read_intra_cookie_jars",
    "read_embedded_attendo_tokens",
    "read_embedded_intra_cookie_jar",
    "clear_embedded_web_cookies",
]
