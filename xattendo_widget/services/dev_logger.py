"""Dev-only structured JSONL event logger (no-op in bytecode .pyz user bundles)."""

import datetime
import faulthandler
import json
import os
from pathlib import Path
import sys
import threading
import time
import traceback
from typing import Any, Dict, Optional
import zipfile

from xattendo_widget.constants import REPO_DIR

DEV_LOGS_DIR_NAME = ".dev_logs"
MAX_LOG_BYTES = 5 * 1024 * 1024  # 5 MB per rotated file
RETENTION_DAYS = 7
_SENSITIVE_KEY_TOKENS = (
    "token",
    "cookie",
    "secret",
    "password",
    "authorization",
    "auth",
)


def is_bundled_pyz(repo_dir: str = REPO_DIR) -> bool:
    """Return True when executing from a packaged .pyz zipapp archive."""
    return bool(repo_dir) and os.path.isfile(repo_dir) and zipfile.is_zipfile(repo_dir)


def _is_test_runner() -> bool:
    return "unittest" in sys.modules or "pytest" in sys.modules


def _parse_env_bool(raw: Optional[str]) -> Optional[bool]:
    if raw is None:
        return None
    val = raw.strip().lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    return None


def is_dev_logging_allowed(
    cli_flag: Optional[bool] = None,
    *,
    repo_dir: str = REPO_DIR,
    allow_in_tests: bool = False,
) -> bool:
    """Return True only when running from dev source (never in optimize=2 .pyz bundles)."""
    if not __debug__:
        return False
    if is_bundled_pyz(repo_dir):
        return False
    if cli_flag is False:
        return False
    env_flag = _parse_env_bool(os.environ.get("XATTENDO_DEV_LOG"))
    if cli_flag is True:
        return True
    if env_flag is not None:
        return env_flag
    if not allow_in_tests and _is_test_runner():
        return False
    return True


def redact_value(value: Any, key_hint: str = "") -> Any:
    """Recursively redact sensitive keys (cookies, tokens, secrets) before logging."""
    low = key_hint.lower()
    if low and any(tok in low for tok in _SENSITIVE_KEY_TOKENS):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(k): redact_value(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


class DevEventLogger:
    """Thread-safe JSONL event logger with daily filenames, size rotation, and retention."""

    def __init__(
        self,
        enabled: bool = False,
        log_dir: Optional[Path] = None,
        max_bytes: int = MAX_LOG_BYTES,
        retention_days: int = RETENTION_DAYS,
    ) -> None:
        self._enabled = bool(enabled) and __debug__
        self._log_dir = log_dir or Path(REPO_DIR) / DEV_LOGS_DIR_NAME
        self._max_bytes = max(1024, int(max_bytes))
        self._retention_days = max(1, int(retention_days))
        self._lock = threading.Lock()
        self._last_prune_day: str = ""
        self._last_throttle: Dict[str, float] = {}

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def log_dir(self) -> Path:
        return self._log_dir

    def configure(
        self,
        enabled: bool,
        log_dir: Optional[Path] = None,
        max_bytes: Optional[int] = None,
        retention_days: Optional[int] = None,
    ) -> None:
        with self._lock:
            self._enabled = bool(enabled) and __debug__
            if log_dir is not None:
                self._log_dir = log_dir
            if max_bytes is not None:
                self._max_bytes = max(1024, int(max_bytes))
            if retention_days is not None:
                self._retention_days = max(1, int(retention_days))
            self._last_prune_day = ""
            self._last_throttle.clear()

    def _active_file(self, day_str: str) -> Path:
        base = self._log_dir / f"events-{day_str}.jsonl"
        if not base.exists() or base.stat().st_size < self._max_bytes:
            return base
        idx = 1
        while True:
            cand = self._log_dir / f"events-{day_str}.{idx}.jsonl"
            if not cand.exists() or cand.stat().st_size < self._max_bytes:
                return cand
            idx += 1

    def _prune_old_files(self, today: datetime.date) -> None:
        day_str = today.isoformat()
        if self._last_prune_day == day_str:
            return
        self._last_prune_day = day_str
        if not self._log_dir.is_dir():
            return
        cutoff = today - datetime.timedelta(days=self._retention_days)
        for path in self._log_dir.glob("events-*.jsonl"):
            stem = path.name[len("events-") :]
            date_part = stem[:10]
            try:
                fdate = datetime.date.fromisoformat(date_part)
            except ValueError:
                continue
            if fdate < cutoff:
                try:
                    path.unlink()
                except OSError:
                    pass

    def log(
        self,
        category: str,
        event: str,
        data: Optional[Dict[str, Any]] = None,
        *,
        throttle_key: Optional[str] = None,
        min_interval_sec: float = 0.0,
        now_dt: Optional[datetime.datetime] = None,
    ) -> bool:
        if not self._enabled or not __debug__:
            return False
        mono = time.monotonic()
        dt = now_dt or datetime.datetime.now(datetime.timezone.utc).astimezone()
        with self._lock:
            if throttle_key and min_interval_sec > 0.0:
                prev = self._last_throttle.get(throttle_key)
                if prev is not None and (mono - prev) < min_interval_sec:
                    return False
                self._last_throttle[throttle_key] = mono

            record = {
                "ts": dt.isoformat(timespec="milliseconds"),
                "mono": round(mono, 3),
                "pid": os.getpid(),
                "cat": str(category),
                "event": str(event),
                "data": redact_value(data or {}),
            }
            line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
            try:
                self._log_dir.mkdir(parents=True, exist_ok=True)
                self._prune_old_files(dt.date())
                target = self._active_file(dt.date().isoformat())
                with open(target, "a", encoding="utf-8") as fh:
                    fh.write(line)
                return True
            except OSError:
                return False


_LOGGER = DevEventLogger(enabled=False)
_CRASH_HOOKS_INSTALLED = False
_CRASH_FH = None


def _install_crash_hooks(log_dir: Path) -> None:
    """Capture uncaught Python/thread exceptions and native C segfaults to .dev_logs/crash.log."""
    global _CRASH_HOOKS_INSTALLED, _CRASH_FH
    if _CRASH_HOOKS_INSTALLED or not __debug__ or _is_test_runner():
        return
    _CRASH_HOOKS_INSTALLED = True
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        _CRASH_FH = open(log_dir / "crash.log", "a", encoding="utf-8", buffering=1)
        faulthandler.enable(file=_CRASH_FH, all_threads=True)
    except Exception:
        _CRASH_FH = None

    orig_excepthook = sys.excepthook

    def _excepthook(exc_type, exc_val, exc_tb) -> None:
        tb_text = "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
        _LOGGER.log(
            "crash",
            "uncaught_exception",
            {"type": getattr(exc_type, "__name__", str(exc_type)), "error": str(exc_val), "traceback": tb_text},
        )
        if _CRASH_FH is not None:
            try:
                _CRASH_FH.write(f"\n[{datetime.datetime.now().isoformat()}] Uncaught exception:\n{tb_text}\n")
                _CRASH_FH.flush()
            except OSError:
                pass
        orig_excepthook(exc_type, exc_val, exc_tb)

    sys.excepthook = _excepthook

    if hasattr(threading, "excepthook"):
        orig_thread_hook = threading.excepthook

        def _thread_excepthook(args) -> None:
            tb_text = "".join(
                traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
            )
            _LOGGER.log(
                "crash",
                "thread_exception",
                {
                    "thread": getattr(args.thread, "name", "unknown"),
                    "type": getattr(args.exc_type, "__name__", str(args.exc_type)),
                    "error": str(args.exc_value),
                    "traceback": tb_text,
                },
            )
            if _CRASH_FH is not None:
                try:
                    _CRASH_FH.write(
                        f"\n[{datetime.datetime.now().isoformat()}] Thread exception ({getattr(args.thread, 'name', '')}):\n{tb_text}\n"
                    )
                    _CRASH_FH.flush()
                except OSError:
                    pass
            orig_thread_hook(args)

        threading.excepthook = _thread_excepthook


def configure_dev_logger(
    cli_flag: Optional[bool] = None,
    *,
    log_dir: Optional[Path] = None,
    allow_in_tests: bool = False,
) -> bool:
    """Configure the process-wide dev logger; always stays disabled in .pyz bundles."""
    if not __debug__:
        return False
    enabled = is_dev_logging_allowed(
        cli_flag=cli_flag,
        allow_in_tests=allow_in_tests,
    )
    _LOGGER.configure(enabled=enabled, log_dir=log_dir)
    if enabled:
        _install_crash_hooks(_LOGGER.log_dir)
    return enabled


def get_dev_logger() -> DevEventLogger:
    return _LOGGER


def log_dev_event(
    category: str,
    event: str,
    data: Optional[Dict[str, Any]] = None,
    *,
    throttle_key: Optional[str] = None,
    min_interval_sec: float = 0.0,
) -> bool:
    """Emit a dev event; compiles out / no-ops cleanly in production .pyz builds."""
    if not __debug__:
        return False
    return _LOGGER.log(
        category,
        event,
        data,
        throttle_key=throttle_key,
        min_interval_sec=min_interval_sec,
    )
