"""Self-update service supporting GitHub Releases redirect, SSE push notifications, and custom manifests."""

from dataclasses import dataclass
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from typing import Callable, List, Optional, Tuple

from xattendo_widget import __version__
from xattendo_widget.constants import (
    INSTALL_BIN_PATH,
    UPDATE_MANIFEST_URL,
    UPDATE_SSE_CHECK_COOLDOWN_SECONDS,
    UPDATE_SSE_URL,
)

_SEMVER_RE = re.compile(r'^v?\d+(?:\.\d+)+$', re.IGNORECASE)


def parse_semver(version_str: str) -> Tuple[int, ...]:
    cleaned = (version_str or '').strip().lstrip('vV')
    parts = []
    for token in cleaned.split('.'):
        digits = ''.join(ch for ch in token if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def is_newer_version(remote: str, local: str = __version__) -> bool:
    return parse_semver(remote) > parse_semver(local)


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    download_url: str
    notes: str = ''
    mandatory: bool = True


def _trim_notes(raw: str, max_len: int = 240) -> str:
    text = (raw or '').strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + '…'


def extract_github_repo_slug(url: str) -> Optional[str]:
    """Extract 'owner/repo' from GitHub web or API /releases/latest URLs."""
    parsed = urllib.parse.urlparse((url or '').strip())
    host = (parsed.netloc or '').lower()
    path = (parsed.path or '').rstrip('/')
    if host == 'github.com':
        parts = [p for p in path.split('/') if p]
        if len(parts) == 4 and parts[2] == 'releases' and parts[3] == 'latest':
            return f'{parts[0]}/{parts[1]}'
    elif host == 'api.github.com':
        parts = [p for p in path.split('/') if p]
        if len(parts) == 5 and parts[0] == 'repos' and parts[3] == 'releases' and parts[4] == 'latest':
            return f'{parts[1]}/{parts[2]}'
    return None


def parse_github_release_tag_from_location(location: str) -> Optional[str]:
    """Parse the release tag from a GitHub /releases/tag/<tag> redirect Location."""
    parsed = urllib.parse.urlparse((location or '').strip())
    marker = '/releases/tag/'
    idx = (parsed.path or '').find(marker)
    if idx < 0:
        return None
    tail = parsed.path[idx + len(marker):].strip('/')
    if not tail:
        return None
    tag = urllib.parse.unquote(tail.split('/', 1)[0]).strip()
    return tag or None


def should_trigger_update_from_sse(
    event_type: str,
    data_str: str,
    current_version: str = __version__,
) -> bool:
    """Decide whether an SSE event should wake up a verified GitHub update check."""
    if (event_type or '').strip().lower() in ('open', 'keepalive'):
        return False
    raw = (data_str or '').strip()
    if not raw:
        return False

    msg = raw
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            if 'event' in obj and str(obj.get('event') or '').strip().lower() != 'message':
                return False
            msg = str(obj.get('message') or obj.get('version') or obj.get('tag') or '').strip()
    except (ValueError, TypeError):
        msg = raw

    if msg and _SEMVER_RE.match(msg):
        return is_newer_version(msg, current_version)
    return True


def parse_update_manifest(data: dict) -> Optional[UpdateInfo]:
    """Parse custom version.json or GitHub Releases API payload into UpdateInfo."""
    if not isinstance(data, dict):
        return None

    # Format 1: Custom version.json -> {"version": "1.1.0", "download_url": "https://..."}
    if 'version' in data and 'download_url' in data:
        ver = str(data.get('version') or '').strip()
        url = str(data.get('download_url') or '').strip()
        if not ver or not url:
            return None
        notes = _trim_notes(str(data.get('notes') or ''))
        mandatory = bool(data.get('mandatory', True))
        return UpdateInfo(version=ver, download_url=url, notes=notes, mandatory=mandatory)

    # Format 2: GitHub Releases API -> {"tag_name": "v1.1.0", "assets": [...]}
    tag = str(data.get('tag_name') or '').strip()
    assets = data.get('assets')
    if tag and isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get('name', ''))
            if name.endswith('.pyz') or name == 'xattendo-widget':
                url = str(asset.get('browser_download_url', '') or '').strip()
                if not url:
                    continue
                body = str(data.get('body') or '')
                mandatory = '[optional]' not in body.lower()
                return UpdateInfo(version=tag, download_url=url, notes=_trim_notes(body), mandatory=mandatory)
    return None


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Stop urllib from following 301/302 redirects so Location can be inspected directly."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class UpdateService:
    def __init__(
        self,
        manifest_url: str = UPDATE_MANIFEST_URL,
        sse_url: str = UPDATE_SSE_URL,
        sse_cooldown_seconds: float = UPDATE_SSE_CHECK_COOLDOWN_SECONDS,
    ) -> None:
        self.manifest_url = (manifest_url or '').strip()
        self.sse_url = (sse_url or '').strip()
        self._sse_cooldown = max(1.0, float(sse_cooldown_seconds))
        self.latest_info: Optional[UpdateInfo] = None

        self._sse_stop = threading.Event()
        self._sse_thread: Optional[threading.Thread] = None
        self._sse_lock = threading.Lock()
        self._sse_active_resp = None
        self._last_sse_check_mono: Optional[float] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.manifest_url)

    @property
    def is_push_configured(self) -> bool:
        return bool(self.sse_url and self.is_configured)

    def check_async(
        self,
        on_result: Callable[[Optional[str], Optional[str], Optional[str]], None],
    ) -> None:
        """
        Check for a newer release in a background thread.
        Calls on_result(remote_version, download_url, error_message).
        """
        if not self.is_configured:
            on_result(None, None, 'Update URL not configured')
            return

        def worker() -> None:
            try:
                info = self._fetch_manifest_info()
                if info and is_newer_version(info.version, __version__):
                    self.latest_info = info
                    on_result(info.version, info.download_url, None)
                else:
                    on_result(None, None, None)
            except Exception as exc:
                on_result(None, None, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def start_push_listener(
        self,
        on_result: Callable[[Optional[str], Optional[str], Optional[str]], None],
    ) -> bool:
        """Start background SSE push listener that triggers verified GitHub update checks."""
        if not self.is_push_configured:
            return False

        with self._sse_lock:
            if self._sse_thread is not None and self._sse_thread.is_alive():
                return True
            self._sse_stop.clear()
            thread = threading.Thread(
                target=self._sse_loop,
                args=(on_result,),
                daemon=True,
                name='xattendo-update-sse',
            )
            self._sse_thread = thread
            thread.start()
            return True

    def stop_push_listener(self) -> None:
        """Stop the background SSE push listener and close any active stream."""
        self._sse_stop.set()
        with self._sse_lock:
            resp = self._sse_active_resp
            self._sse_active_resp = None
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass

    def _sse_loop(
        self,
        on_result: Callable[[Optional[str], Optional[str], Optional[str]], None],
    ) -> None:
        backoff = 2.0
        while not self._sse_stop.is_set():
            saw_valid = False
            resp = None
            try:
                req = urllib.request.Request(
                    self.sse_url,
                    headers={
                        'Accept': 'text/event-stream',
                        'Cache-Control': 'no-cache',
                        'User-Agent': f'XattendoDesktopWidget/{__version__}',
                    },
                )
                resp = urllib.request.urlopen(req, timeout=65)
                with self._sse_lock:
                    if self._sse_stop.is_set():
                        try:
                            resp.close()
                        except Exception:
                            pass
                        break
                    self._sse_active_resp = resp
                saw_valid = self._consume_sse_stream(resp, on_result)
            except Exception:
                pass
            finally:
                with self._sse_lock:
                    if self._sse_active_resp is resp:
                        self._sse_active_resp = None
                if resp is not None:
                    try:
                        resp.close()
                    except Exception:
                        pass

            if self._sse_stop.is_set():
                break
            backoff = 2.0 if saw_valid else min(60.0, backoff * 2.0)
            self._sse_stop.wait(backoff)

    def _consume_sse_stream(
        self,
        stream,
        on_result: Callable[[Optional[str], Optional[str], Optional[str]], None],
        current_version: str = __version__,
    ) -> bool:
        """Parse an SSE stream and trigger a rate-limited verified check on relevant events."""
        saw_valid_line = False
        event_type = 'message'
        data_lines: List[str] = []

        while not self._sse_stop.is_set():
            raw_line = stream.readline()
            if not raw_line:
                break
            if isinstance(raw_line, bytes):
                line = raw_line.decode('utf-8', errors='replace')
            else:
                line = str(raw_line)
            line = line.rstrip('\r\n')

            if line == '':
                if data_lines:
                    data_str = '\n'.join(data_lines)
                    if should_trigger_update_from_sse(event_type, data_str, current_version=current_version):
                        now_mono = time.monotonic()
                        if self._last_sse_check_mono is None or (now_mono - self._last_sse_check_mono) >= self._sse_cooldown:
                            self._last_sse_check_mono = now_mono
                            self.check_async(on_result)
                    event_type = 'message'
                    data_lines.clear()
                continue

            if line.startswith(':'):
                saw_valid_line = True
                continue
            if line.startswith('event:'):
                saw_valid_line = True
                event_type = line[6:].strip() or 'message'
                continue
            if line.startswith('data:'):
                saw_valid_line = True
                data_lines.append(line[5:].lstrip(' '))

        return saw_valid_line

    def download_and_apply_async(
        self,
        download_url: str,
        on_complete: Callable[[bool, str], None],
    ) -> None:
        """Download new .pyz bundle, verify it, replace ~/.local/bin/xattendo-widget atomically."""
        def worker() -> None:
            tmp_path = INSTALL_BIN_PATH + '.tmp'
            try:
                os.makedirs(os.path.dirname(INSTALL_BIN_PATH), exist_ok=True)
                req = urllib.request.Request(
                    download_url,
                    headers={'User-Agent': f'XattendoDesktopWidget/{__version__}'},
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    payload = resp.read()

                with open(tmp_path, 'wb') as f:
                    f.write(payload)

                if not zipfile.is_zipfile(tmp_path):
                    raise ValueError('Downloaded file is not a valid widget bundle.')

                with zipfile.ZipFile(tmp_path, 'r') as zf:
                    names = zf.namelist()
                    if '__main__.py' not in names and '__main__.pyc' not in names:
                        raise ValueError('Bundle is missing entrypoint.')

                os.chmod(tmp_path, 0o755)
                os.replace(tmp_path, INSTALL_BIN_PATH)
                on_complete(True, INSTALL_BIN_PATH)
            except Exception as exc:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                on_complete(False, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def restart_installed() -> None:
        if os.path.exists(INSTALL_BIN_PATH):
            os.execv(INSTALL_BIN_PATH, [INSTALL_BIN_PATH])
        else:
            os.execv(sys.executable, [sys.executable] + sys.argv)

    def _fetch_github_redirect_info(
        self,
        repo_slug: str,
        local_version: str = __version__,
    ) -> Optional[UpdateInfo]:
        """Check latest release tag via non-rate-limited GitHub /releases/latest HEAD redirect."""
        latest_url = f'https://github.com/{repo_slug}/releases/latest'
        opener = urllib.request.build_opener(_NoRedirectHandler())
        req = urllib.request.Request(
            latest_url,
            method='HEAD',
            headers={'User-Agent': f'XattendoDesktopWidget/{__version__}'},
        )
        location = ''
        try:
            with opener.open(req, timeout=10) as resp:
                location = str(resp.headers.get('Location') or resp.geturl() or '')
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308):
                location = str(exc.headers.get('Location') or '')
            else:
                raise

        tag = parse_github_release_tag_from_location(location)
        if not tag:
            return None

        download_url = f'https://github.com/{repo_slug}/releases/download/{tag}/xattendo-widget.pyz'
        if not is_newer_version(tag, local_version):
            return UpdateInfo(version=tag, download_url=download_url)

        # Best-effort enrichment for release notes / [optional] flag; safe if rate-limited
        try:
            tag_api = f'https://api.github.com/repos/{repo_slug}/releases/tags/{urllib.parse.quote(tag, safe="")}'
            api_req = urllib.request.Request(
                tag_api,
                headers={
                    'User-Agent': f'XattendoDesktopWidget/{__version__}',
                    'Accept': 'application/vnd.github+json, application/json',
                },
            )
            with urllib.request.urlopen(api_req, timeout=4) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            enriched = parse_update_manifest(data)
            if enriched is not None:
                return enriched
        except Exception:
            pass

        return UpdateInfo(version=tag, download_url=download_url, notes='', mandatory=True)

    def _fetch_manifest_info(self) -> Optional[UpdateInfo]:
        repo_slug = extract_github_repo_slug(self.manifest_url)
        if repo_slug:
            try:
                info = self._fetch_github_redirect_info(repo_slug)
                if info is not None:
                    return info
            except Exception:
                if 'api.github.com' not in self.manifest_url.lower():
                    raise

        req = urllib.request.Request(
            self.manifest_url,
            headers={
                'User-Agent': f'XattendoDesktopWidget/{__version__}',
                'Accept': 'application/vnd.github+json, application/json',
            },
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))

        return parse_update_manifest(data)

    def _fetch_manifest(self) -> Tuple[Optional[str], Optional[str]]:
        info = self._fetch_manifest_info()
        if info:
            return (info.version, info.download_url)
        return (None, None)
