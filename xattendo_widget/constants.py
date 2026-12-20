"""Application constants, paths, and Xattendo standalone defaults."""

import os
import zipfile

APP_NAME = "Xattendo Desktop Widget"
CAMPUS_TIMEZONE = "Africa/Casablanca"
ATTENDANCE_ROUNDING_OFFSET_SECONDS = (60 - 35) * 60  # 1500s: 35m past hour rounds up

ATTENDO_PROFILE_URL = "https://attendo.1337.ma/students/profile"
ATTENDO_LOGIN_URL = "https://attendo.1337.ma/students/login"
INTRA_PROFILE_URL = "https://profile.intra.42.fr/"

LOCK_STATE_FILE = "/run/42-lock/seat0.json"
LIVE_ESTIMATE_LEDGER_FILE = os.path.expanduser(
    "~/.local/share/live_estimate/sessions.json"
)
SHARED_HISTORY_DB = os.path.expanduser(
    "~/.local/state/logged-time/history/locks.sqlite3"
)
LEGACY_ARCHIVE_DB = os.path.expanduser("~/.local/state/logged-time/locks.sqlite3")

# GitHub Releases endpoint (non-rate-limited redirect) + optional SSE push topic
UPDATE_MANIFEST_URL = os.environ.get(
    "XATTENDO_UPDATE_URL",
    "https://github.com/ael-biss/xattendo-widget/releases/latest",
)
UPDATE_SSE_URL = os.environ.get(
    "XATTENDO_UPDATE_SSE_URL",
    "https://ntfy.sh/xattendo-widget-updates-aelbiss/sse",
)
UPDATE_POLL_INTERVAL_SECONDS = 180
UPDATE_SSE_CHECK_COOLDOWN_SECONDS = 15.0
UPDATE_UNLOCK_CHECK_COOLDOWN_SECONDS = 60.0

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(PACKAGE_DIR)

DATA_DIR = os.path.expanduser("~/.local/share/xattendo-widget")
SESSIONS_LEDGER_FILE = os.path.join(DATA_DIR, "sessions.json")
SESSIONS_LOCK_FILE = os.path.join(DATA_DIR, "sessions.lock")

INSTALL_BIN_PATH = os.path.expanduser("~/.local/bin/xattendo-widget")
DESKTOP_APP_ID = "xattendo-desktop-widget"
APPLICATIONS_DIR = os.path.expanduser("~/.local/share/applications")
DESKTOP_ENTRY_FILE = os.path.join(APPLICATIONS_DIR, f"{DESKTOP_APP_ID}.desktop")
CONFIG_DIR = os.path.expanduser("~/.config/xattendo-widget")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")


def _resolve_assets_dir() -> str:
    """Use repo assets/ in dev mode, or extract bundled assets from .pyz into ~/.local/share/xattendo-widget/assets."""
    local_assets = os.path.join(REPO_DIR, "assets")
    if os.path.isdir(local_assets) and os.path.exists(
        os.path.join(local_assets, "xattendo.svg")
    ):
        return local_assets

    extracted_dir = os.path.join(DATA_DIR, "assets")
    os.makedirs(extracted_dir, exist_ok=True)

    # When running from a single-file .pyz bundle, REPO_DIR is the .pyz archive path
    if os.path.isfile(REPO_DIR) and zipfile.is_zipfile(REPO_DIR):
        with zipfile.ZipFile(REPO_DIR, "r") as zf:
            for name in zf.namelist():
                if name.startswith("assets/") and not name.endswith("/"):
                    rel = os.path.basename(name)
                    target = os.path.join(extracted_dir, rel)
                    if not os.path.exists(target):
                        with zf.open(name) as src, open(target, "wb") as dst:
                            dst.write(src.read())
    return extracted_dir


ASSETS_DIR = _resolve_assets_dir()
DEFAULT_ICON_PATH = os.path.join(ASSETS_DIR, "xattendo.svg")
DONE_ICON_PATH = os.path.join(ASSETS_DIR, "xattendo_done.svg")
ALERT_ICON_PATH = os.path.join(ASSETS_DIR, "xattendo_alert.svg")
PIN_ICON_PATH = os.path.join(ASSETS_DIR, "pin_icon.svg")
RELOAD_ICON_PATH = os.path.join(ASSETS_DIR, "reload_icon.svg")
SETTINGS_ICON_PATH = os.path.join(ASSETS_DIR, "settings-general.svg")
AUTHOR_AVATAR_PATH = os.path.join(ASSETS_DIR, "author_avatar.png")

AUTHOR_NAME = "Abderrahman"
AUTHOR_GITHUB_HANDLE = "ael-biss"
GITHUB_REPO_SLUG = "ael-biss/xattendo-widget"
GITHUB_REPO_URL = "https://github.com/ael-biss/xattendo-widget"

DEFAULT_PERIOD_TARGET_HOURS = 30.0
MIN_PERIOD_TARGET_HOURS = 30.0
MAX_PERIOD_TARGET_HOURS = 200.0
DEFAULT_REFRESH_INTERVAL = 120
DEFAULT_ALMOST_GOAL_MINUTES = 15
DEFAULT_MANUAL_DAILY_TARGET_MINUTES = 240
MIN_MANUAL_DAILY_TARGET_MINUTES = 15
MAX_MANUAL_DAILY_TARGET_MINUTES = 1440
DEFAULT_IDLE_FLASH_SECONDS = 270
MIN_IDLE_FLASH_SECONDS = 5
MAX_IDLE_FLASH_SECONDS = 300
IDLE_FLASH_INTERVAL_MS = 450
DEFAULT_IDLE_OVERLAY_COLOR = "#ef4444"
DEFAULT_IDLE_OVERLAY_OPACITY = 0.25
MIN_IDLE_OVERLAY_OPACITY = 0.05
MAX_IDLE_OVERLAY_OPACITY = 0.85
DEFAULT_IDLE_OVERLAY_SIZE_PCT = 100
MIN_IDLE_OVERLAY_SIZE_PCT = 10
MAX_IDLE_OVERLAY_SIZE_PCT = 100
DEFAULT_IDLE_OVERLAY_POS_X = 0.5
DEFAULT_IDLE_OVERLAY_POS_Y = 0.5
OVERLAY_SIZE_PRESETS = (("small", 25), ("medium", 50), ("large", 75), ("full", 100))
OVERLAY_POSITION_PRESETS = (
    ("top_left", 0.0, 0.0),
    ("top_right", 1.0, 0.0),
    ("center", 0.5, 0.5),
    ("bottom_left", 0.0, 1.0),
    ("bottom_right", 1.0, 1.0),
)
IDLE_OVERLAY_PRESET_COLORS = (
    "#ef4444",
    "#fbd876",
    "#4fb3ff",
    "#a855f7",
    "#3d9268",
    "#f8fafc",
)
DEFAULT_SOUND_ENABLED = False
DEFAULT_SOUND_VOLUME = 50
MIN_SOUND_VOLUME = 0
MAX_SOUND_VOLUME = 100
VALID_SOUND_PRESETS = ("soft_chime", "double_beep", "radar_ping", "warm_bell")
DEFAULT_SOUND_PRESET = "soft_chime"
IDLE_SOUND_REPEAT_SECONDS = 12.0
