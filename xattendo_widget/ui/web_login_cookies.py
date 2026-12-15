"""Cookie inspection and extraction helpers for WebLoginWindow."""

import time
from typing import List, Tuple

from xattendo_widget.services.account_linker import (
    format_cookie_header,
    has_intra_session_cookie,
    is_attendo_login_uri,
    is_signed_in_intra_uri,
)


def is_soup_cookie_expired(cookie) -> bool:
    """Return True if a Soup.Cookie has an expiration timestamp in the past."""
    try:
        exp = cookie.get_expires()
    except Exception:
        return False
    if exp is None:
        return False
    try:
        if hasattr(exp, "to_time_t"):
            return int(exp.to_time_t()) <= int(time.time())
        if hasattr(exp, "to_unix"):
            return int(exp.to_unix()) <= int(time.time())
    except Exception:
        pass
    return False


def extract_attendo_token(cookies) -> str:
    """Extract an unexpired Attendo student_token from Soup.Cookie list."""
    for c in cookies:
        if is_soup_cookie_expired(c):
            continue
        if c.get_name() == "student_token" and c.get_value():
            return str(c.get_value()).strip()
    return ""


def collect_unexpired_cookie_pairs(cookies) -> List[Tuple[str, str]]:
    """Collect (name, value) tuples for all unexpired Soup.Cookie entries."""
    pairs: List[Tuple[str, str]] = []
    for c in cookies or []:
        if is_soup_cookie_expired(c):
            continue
        pairs.append((c.get_name(), c.get_value()))
    return pairs


def build_signed_in_intra_cookie(uri: str, pairs: List[Tuple[str, str]]) -> str:
    """Return formatted Cookie header only when URI is signed-in Intra with a session cookie."""
    if is_attendo_login_uri(uri):
        return ""
    cookie_hdr = format_cookie_header(pairs)
    if is_signed_in_intra_uri(uri) and cookie_hdr and has_intra_session_cookie(pairs):
        return cookie_hdr
    return ""
