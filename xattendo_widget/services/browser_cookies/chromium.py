"""Chromium-family browser cookie discovery, decryption, and extraction."""

import hashlib
from http.cookiejar import Cookie
import os
from pathlib import Path
import sqlite3
import time
from typing import Callable, Iterable, List, Optional

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from xattendo_widget.services.browser_cookies.sqlite_utils import (
    make_cookie,
    query_sqlite_readonly,
)


def _chromium_cookie_files(browser: str) -> List[Path]:
    home = Path.home()
    cfg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    if browser == "brave":
        roots = [
            cfg / "BraveSoftware/Brave-Browser",
            home / ".var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser",
        ]
    elif browser == "chrome":
        roots = [
            cfg / "google-chrome",
            cfg / "google-chrome-beta",
            home / ".var/app/com.google.Chrome/config/google-chrome",
        ]
    elif browser == "vivaldi":
        roots = [
            cfg / "vivaldi",
            home / ".var/app/com.vivaldi.Vivaldi/config/vivaldi",
        ]
    elif browser == "opera":
        roots = [
            cfg / "opera",
            cfg / "opera-developer",
        ]
    elif browser == "edge":
        roots = [
            cfg / "microsoft-edge",
            cfg / "microsoft-edge-beta",
            home / ".var/app/com.microsoft.Edge/config/microsoft-edge",
        ]
    else:
        roots = [
            cfg / "chromium",
            home / "snap/chromium/common/chromium",
            home / ".var/app/org.chromium.Chromium/config/chromium",
        ]
    files: List[Path] = []
    for root in roots:
        for profile in [root / "Default", *sorted(root.glob("Profile *"))]:
            for db in (profile / "Network/Cookies", profile / "Cookies"):
                if db.is_file():
                    files.append(db)
    return files


def derive_chromium_key(secret: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha1", secret, b"saltysalt", 1, 16)


def get_keyring_secret(browser: str) -> bytes:
    """Query GNOME Keyring / SecretService for Chromium's Safe Storage password."""
    app_names = {
        "brave": ("Brave Safe Storage", "brave"),
        "chrome": ("Chrome Safe Storage", "chrome"),
        "chromium": ("Chromium Safe Storage", "chromium"),
        "vivaldi": ("Vivaldi Safe Storage", "vivaldi"),
        "opera": ("Opera Safe Storage", "opera"),
        "edge": ("Microsoft Edge Safe Storage", "microsoft-edge"),
    }.get(browser, ("Chrome Safe Storage",))
    try:
        import secretstorage  # type: ignore

        bus = secretstorage.dbus_init()
        collection = secretstorage.get_default_collection(bus)
        if collection.is_locked():
            return b"peanuts"
        for item in collection.get_all_items():
            attrs = item.get_attributes()
            label = item.get_label()
            if label in app_names or attrs.get("application") in app_names:
                sec = item.get_secret()
                if sec:
                    return sec
    except Exception:
        pass
    return b"peanuts"


def decrypt_chromium_value(
    encrypted_value: bytes, key: bytes, db_version: int = 24
) -> str:
    """Decrypt a Chromium v10/v11 AES-128-CBC cookie blob, handling v24+ 32-byte host-hash prefix."""
    if not encrypted_value:
        return ""
    prefix = encrypted_value[:3]
    if prefix not in (b"v10", b"v11"):
        return encrypted_value.decode("utf-8", errors="replace")

    ciphertext = encrypted_value[3:]
    if not ciphertext or (len(ciphertext) % 16) != 0:
        return ""

    cipher = Cipher(algorithms.AES(key), modes.CBC(b" " * 16))
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    raw = unpadder.update(padded) + unpadder.finalize()

    if db_version >= 24 and len(raw) >= 32:
        raw = raw[32:]
    text = raw.decode("utf-8", errors="replace")
    if not text or any(ord(ch) < 0x20 or ord(ch) > 0x7E for ch in text):
        return ""
    return text


def chromium_expiry_to_unix(expires_utc: int) -> Optional[int]:
    if not expires_utc:
        return None
    unix_sec = int(expires_utc / 1_000_000 - 11644473600)
    return unix_sec if unix_sec > 0 else None


def read_chromium_db_version(conn: sqlite3.Connection) -> int:
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'version'").fetchone()
        if row and row[0] is not None:
            return int(row[0])
    except sqlite3.Error:
        pass
    return 0


def read_chromium_cookies_by_profile(
    browser: str,
    domain_suffixes: Iterable[str],
    cookie_files_fn: Optional[Callable[[str], List[Path]]] = None,
) -> List[List[Cookie]]:
    now = int(time.time())
    suffixes = tuple(domain_suffixes)
    per_profile: List[List[Cookie]] = []
    v10_key = derive_chromium_key(b"peanuts")
    v11_key: Optional[bytes] = None

    for db_path in (cookie_files_fn or _chromium_cookie_files)(browser):

        def _q(conn: sqlite3.Connection):
            db_ver = read_chromium_db_version(conn)
            rows = conn.execute(
                "SELECT host_key, path, is_secure, expires_utc, name, value, encrypted_value FROM cookies"
            ).fetchall()
            return (db_ver, rows)

        res = query_sqlite_readonly(db_path, _q)
        if not res:
            continue
        db_ver, rows = res
        profile_cookies: List[Cookie] = []
        for host, path, is_sec, exp_utc, name, plain_val, enc_val in rows:
            clean_host = str(host or "").lstrip(".")
            if not any(
                clean_host == s or clean_host.endswith("." + s) for s in suffixes
            ):
                continue
            exp = chromium_expiry_to_unix(int(exp_utc or 0))
            if exp is not None and exp <= now:
                continue
            val = str(plain_val or "")
            if not val and enc_val:
                blob = bytes(enc_val)
                if blob.startswith(b"v11"):
                    if v11_key is None:
                        v11_key = derive_chromium_key(get_keyring_secret(browser))
                    key = v11_key
                else:
                    key = v10_key
                try:
                    val = decrypt_chromium_value(blob, key, db_ver)
                except Exception:
                    continue
            if not val:
                continue
            profile_cookies.append(make_cookie(host, path, is_sec, exp, str(name), val))
        if profile_cookies:
            per_profile.append(profile_cookies)
    return per_profile


def read_chromium_cookies(
    browser: str,
    domain_suffixes: Iterable[str],
    cookie_files_fn: Optional[Callable[[str], List[Path]]] = None,
) -> List[Cookie]:
    found: List[Cookie] = []
    for batch in read_chromium_cookies_by_profile(
        browser, domain_suffixes, cookie_files_fn=cookie_files_fn
    ):
        found.extend(batch)
    return found
