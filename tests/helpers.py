"""Shared test helpers and fixtures for Xattendo Desktop Widget tests."""

import os

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from xattendo_widget.services.browser_cookies import _derive_chromium_key


def has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def encrypt_chromium_cookie(plaintext: bytes, secret: bytes = b"peanuts") -> bytes:
    key = _derive_chromium_key(secret)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(b" " * 16))
    enc = cipher.encryptor()
    return b"v10" + enc.update(padded) + enc.finalize()
