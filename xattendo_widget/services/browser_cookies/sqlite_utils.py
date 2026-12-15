"""Shared SQLite read-only snapshot and browser ordering helpers."""

from http.cookiejar import Cookie
from pathlib import Path
import shutil
import sqlite3
import tempfile
from typing import Optional, Tuple


def query_sqlite_readonly(db_path: Path, query_fn):
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1)
        try:
            return query_fn(conn)
        finally:
            conn.close()
    except (OSError, sqlite3.Error):
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                snap = Path(tmpdir) / db_path.name
                shutil.copy2(db_path, snap)
                wal = db_path.with_name(f"{db_path.name}-wal")
                if wal.is_file():
                    shutil.copy2(wal, snap.with_name(f"{snap.name}-wal"))
                conn = sqlite3.connect(f"file:{snap}?mode=ro", uri=True, timeout=1)
                try:
                    return query_fn(conn)
                finally:
                    conn.close()
        except (OSError, sqlite3.Error):
            return None


def browser_order(browser_pref: str) -> Tuple[str, ...]:
    pref = (browser_pref or "auto").strip().lower()
    if pref == "none":
        return ()
    if pref in ("brave", "firefox", "chrome", "chromium", "vivaldi", "opera", "edge"):
        return (pref,)
    return ("brave", "firefox", "chrome", "chromium", "vivaldi", "opera", "edge")


def make_cookie(
    host: str,
    path: Optional[str],
    is_sec: object,
    exp: Optional[int],
    name: str,
    value: str,
) -> Cookie:
    domain = str(host)
    return Cookie(
        version=0,
        name=str(name),
        value=value,
        port=None,
        port_specified=False,
        domain=domain,
        domain_specified=domain.startswith("."),
        domain_initial_dot=domain.startswith("."),
        path=str(path or "/"),
        path_specified=True,
        secure=bool(is_sec),
        expires=exp,
        discard=exp is None,
        comment=None,
        comment_url=None,
        rest={},
    )
