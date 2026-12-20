"""Pure version comparison, manifest/redirect parsing, and SSE policy helpers."""

from dataclasses import dataclass
import json
import re
from typing import Optional, Tuple
import urllib.parse
import urllib.request

from xattendo_widget import __version__


_SEMVER_RE = re.compile(r"^v?\d+(?:\.\d+)+(?:-[0-9A-Za-z.-]+)?$", re.IGNORECASE)


def _split_semver(version_str: str) -> Tuple[Tuple[int, ...], str]:
    cleaned = (version_str or "").strip().lstrip("vV")
    core_str, _, pre_str = cleaned.partition("-")
    parts = []
    for token in core_str.split("."):
        digits = "".join(ch for ch in token if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return (tuple(parts) or (0,), pre_str.strip().lower())


def parse_semver(version_str: str) -> Tuple[int, ...]:
    return _split_semver(version_str)[0]


def _prerelease_key(pre_str: str) -> Tuple[Tuple[int, object], ...]:
    if not pre_str:
        return ()
    out = []
    for tok in pre_str.split("."):
        if tok.isdigit():
            out.append((0, int(tok)))
        else:
            out.append((1, tok))
    return tuple(out)


def is_newer_version(remote: str, local: str = __version__) -> bool:
    r_core, r_pre = _split_semver(remote)
    l_core, l_pre = _split_semver(local)
    if r_core != l_core:
        return r_core > l_core
    # Same numeric core: stable (no prerelease) is newer than any prerelease
    if not r_pre and not l_pre:
        return False
    if not r_pre and l_pre:
        return True
    if r_pre and not l_pre:
        return False
    return _prerelease_key(r_pre) > _prerelease_key(l_pre)


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    download_url: str
    notes: str = ""
    mandatory: bool = True


def _trim_notes(raw: str, max_len: int = 240) -> str:
    text = (raw or "").strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def extract_github_repo_slug(url: str) -> Optional[str]:
    """Extract 'owner/repo' from GitHub web or API /releases/latest URLs."""
    parsed = urllib.parse.urlparse((url or "").strip())
    host = (parsed.netloc or "").lower()
    path = (parsed.path or "").rstrip("/")
    if host == "github.com":
        parts = [p for p in path.split("/") if p]
        if len(parts) == 4 and parts[2] == "releases" and parts[3] == "latest":
            return f"{parts[0]}/{parts[1]}"
    elif host == "api.github.com":
        parts = [p for p in path.split("/") if p]
        if (
            len(parts) == 5
            and parts[0] == "repos"
            and parts[3] == "releases"
            and parts[4] == "latest"
        ):
            return f"{parts[1]}/{parts[2]}"
    return None


def parse_github_release_tag_from_location(location: str) -> Optional[str]:
    """Parse the release tag from a GitHub /releases/tag/<tag> redirect Location."""
    parsed = urllib.parse.urlparse((location or "").strip())
    marker = "/releases/tag/"
    idx = (parsed.path or "").find(marker)
    if idx < 0:
        return None
    tail = parsed.path[idx + len(marker) :].strip("/")
    if not tail:
        return None
    tag = urllib.parse.unquote(tail.split("/", 1)[0]).strip()
    return tag or None


def should_trigger_update_from_sse(
    event_type: str,
    data_str: str,
    current_version: str = __version__,
) -> bool:
    """Decide whether an SSE event should wake up a verified GitHub update check."""
    if (event_type or "").strip().lower() in ("open", "keepalive"):
        return False
    raw = (data_str or "").strip()
    if not raw:
        return False

    msg = raw
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            if (
                "event" in obj
                and str(obj.get("event") or "").strip().lower() != "message"
            ):
                return False
            msg = str(
                obj.get("message") or obj.get("version") or obj.get("tag") or ""
            ).strip()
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
    if "version" in data and "download_url" in data:
        ver = str(data.get("version") or "").strip()
        url = str(data.get("download_url") or "").strip()
        if not ver or not url:
            return None
        notes = _trim_notes(str(data.get("notes") or ""))
        mandatory = bool(data.get("mandatory", True))
        return UpdateInfo(
            version=ver, download_url=url, notes=notes, mandatory=mandatory
        )

    # Format 2: GitHub Releases API -> {"tag_name": "v1.1.0", "assets": [...]}
    tag = str(data.get("tag_name") or "").strip()
    assets = data.get("assets")
    if tag and isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name", ""))
            if name.endswith(".pyz") or name == "xattendo-widget":
                url = str(asset.get("browser_download_url", "") or "").strip()
                if not url:
                    continue
                body = str(data.get("body") or "")
                mandatory = "[optional]" not in body.lower()
                return UpdateInfo(
                    version=tag,
                    download_url=url,
                    notes=_trim_notes(body),
                    mandatory=mandatory,
                )
    return None


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Stop urllib from following 301/302 redirects so Location can be inspected directly."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
