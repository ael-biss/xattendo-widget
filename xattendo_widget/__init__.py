"""Xattendo Standalone Desktop & GNOME Top Bar Widget."""

__version__ = "1.4.1-dev.1"


def is_dev_version(version_str: str = __version__) -> bool:
    """Return True when version_str is a dev/prerelease build (e.g. 1.4.1-dev.1)."""
    return "-dev" in (version_str or "").strip().lower()
