"""Pure HTML, Next.js, URI, cookie, and JSON parsers for Attendo and 42 Intra."""

from dataclasses import dataclass
import datetime
from html.parser import HTMLParser
import json
import re
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse

from xattendo_widget.core.calculator import campus_today
from xattendo_widget.models import AttendanceDay, AttendancePeriod


class _ScriptCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_script = False
        self.buffer: List[str] = []
        self.scripts: List[str] = []

    def handle_starttag(self, tag: str, _attrs) -> None:
        if tag == "script":
            self.in_script = True
            self.buffer = []

    def handle_data(self, data: str) -> None:
        if self.in_script:
            self.buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self.in_script:
            self.scripts.append("".join(self.buffer))
            self.in_script = False


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, _attrs) -> None:
        if tag in ("script", "style"):
            self.hidden += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, text: str) -> None:
        if not self.hidden and text.strip():
            self.parts.append(text.strip())


@dataclass(frozen=True)
class ParsedAttendoProfile:
    login: str
    current: Optional[AttendancePeriod]
    previous: Optional[AttendancePeriod]
    live_estimate: Optional[str]
    today_hours: Optional[float]
    target_hours: Optional[float]


def _extract_next_data(html: str) -> str:
    parser = _ScriptCollector()
    parser.feed(html)
    chunks: List[str] = []
    for script in parser.scripts:
        match = re.fullmatch(r"\s*self\.__next_f\.push\((.*)\)\s*", script, re.DOTALL)
        if not match:
            continue
        try:
            payload = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        if (
            isinstance(payload, list)
            and len(payload) > 1
            and isinstance(payload[1], str)
        ):
            chunks.append(payload[1])
    return "".join(chunks)


def _normalize_iso_date(raw: object) -> Optional[str]:
    """Validate and normalize an ISO date or timestamp string to YYYY-MM-DD."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if len(text) < 10:
        return None
    try:
        return datetime.date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return None


def parse_attendo_profile_html(
    html: str, today_iso: Optional[str] = None
) -> ParsedAttendoProfile:
    """Parse Next.js RSC payload and visible target from Attendo's student profile HTML."""
    data = _extract_next_data(html)
    if not data:
        data = html.replace(r"\"", '"')

    estimates = re.findall(
        r'"todayHoursEstimation"\s*:\s*(?:"([0-9]+:[0-9]{2})"|null)', data
    )
    estimate = estimates[-1] if estimates and estimates[-1] else None

    recorded = re.findall(r'"todayHours"\s*:\s*([0-9]+(?:\.[0-9]+)?|null)', data)
    today_hours = float(recorded[-1]) if recorded and recorded[-1] != "null" else None

    logins = re.findall(r'"login"\s*:\s*"([^"\\]+)"', data)
    if not logins:
        raise ValueError("Could not identify student login in Attendo profile HTML.")
    login = logins[-1]

    decoder = json.JSONDecoder()
    deduped_periods: Dict[
        Tuple[str, str], Tuple[str, str, float, List[AttendanceDay]]
    ] = {}
    for match in re.finditer(r'\{\s*"weekStart"\s*:', data):
        try:
            period_obj, _ = decoder.raw_decode(data, match.start())
        except json.JSONDecodeError:
            continue
        if not isinstance(period_obj, dict):
            continue
        start = _normalize_iso_date(period_obj.get("weekStart"))
        end = _normalize_iso_date(period_obj.get("weekEnd"))
        total = period_obj.get("total")
        daily = period_obj.get("daily")
        if not (
            start is not None
            and end is not None
            and type(total) in (int, float)
            and isinstance(daily, list)
        ):
            continue
        days: List[AttendanceDay] = []
        for day_obj in daily:
            if not isinstance(day_obj, dict):
                continue
            d_str = _normalize_iso_date(day_obj.get("date"))
            counted = day_obj.get("counted")
            hours = day_obj.get("hours", day_obj.get("hoursLogged"))
            if (
                d_str is not None
                and isinstance(counted, bool)
                and type(hours) in (int, float)
            ):
                days.append(
                    AttendanceDay(date=d_str, hours=float(hours), counted=counted)
                )
        key = (start, end)
        existing = deduped_periods.get(key)
        if existing is None or len(days) >= len(existing[3]):
            deduped_periods[key] = (start, end, float(total), days)

    if not deduped_periods:
        raise ValueError("Could not find attendance periods in Attendo profile HTML.")

    raw_periods = [deduped_periods[k] for k in sorted(deduped_periods.keys())]
    t_iso = _normalize_iso_date(today_iso) if today_iso else campus_today().isoformat()
    if t_iso is None:
        t_iso = campus_today().isoformat()
    today_date = datetime.date.fromisoformat(t_iso)

    last_start, last_end, last_total, last_days = raw_periods[-1]
    last_counted = sum(1 for d in last_days if d.counted)
    in_last_period = (
        last_counted < 7
        or any(d.date == t_iso for d in last_days)
        or (last_start <= t_iso <= last_end)
    )
    if in_last_period:
        prev_raw = raw_periods[-2] if len(raw_periods) > 1 else None
        current: Optional[AttendancePeriod] = AttendancePeriod(
            "Current period", last_start, last_end, last_total, last_days
        )
        previous: Optional[AttendancePeriod] = (
            AttendancePeriod(
                "Previous period", prev_raw[0], prev_raw[1], prev_raw[2], prev_raw[3]
            )
            if prev_raw
            else None
        )
    else:
        previous = AttendancePeriod(
            "Previous period", last_start, last_end, last_total, last_days
        )
        if t_iso > last_end:
            next_start = datetime.date.fromisoformat(last_end) + datetime.timedelta(
                days=1
            )
            while next_start + datetime.timedelta(days=6) < today_date:
                next_start += datetime.timedelta(days=7)
            next_end = next_start + datetime.timedelta(days=6)
            current = AttendancePeriod(
                "Current period",
                next_start.isoformat(),
                next_end.isoformat(),
                0.0,
                [],
            )
        else:
            current = None

    visible = _VisibleText()
    visible.feed(html)
    target_match = re.search(
        r"Attendance target\s+(\d+(?:\.\d+)?)\s*h\s+per counted-day period",
        " ".join(visible.parts),
        re.IGNORECASE,
    )
    target = float(target_match.group(1)) if target_match else None
    if target is not None and not (0 < target < 10000):
        target = None

    return ParsedAttendoProfile(
        login=login,
        current=current,
        previous=previous,
        live_estimate=estimate,
        today_hours=today_hours,
        target_hours=target,
    )


def format_cookie_header(pairs: Iterable[Tuple[str, str]]) -> str:
    """Format (name, value) pairs into a deduplicated HTTP Cookie header string."""
    ordered: Dict[str, str] = {}
    for raw_name, raw_val in pairs:
        name = str(raw_name or "").strip()
        val = str(raw_val or "").strip()
        if not name or not val:
            continue
        ordered[name] = val
    return "; ".join(f"{k}={v}" for k, v in ordered.items())


def is_signed_in_intra_uri(uri: str) -> bool:
    """Return True when URI is a signed-in 42 Intra app page (including profile-v3)."""
    parsed = urlparse(uri or "")
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    if not (host == "intra.42.fr" or host.endswith(".intra.42.fr")):
        return False
    if host in ("signin.intra.42.fr", "api.intra.42.fr"):
        return False
    path = parsed.path or "/"
    if path.startswith("/users/sign_in") or path.startswith("/users/auth/"):
        return False
    return True


def is_attendo_login_uri(uri: str) -> bool:
    """Return True when URI is Attendo's unauthenticated login page."""
    parsed = urlparse(uri or "")
    host = (parsed.hostname or "").lower()
    path = parsed.path or "/"
    return host == "attendo.1337.ma" and path.startswith("/students/login")


def has_intra_session_cookie(pairs: Iterable[Tuple[str, str]]) -> bool:
    """Return True when cookie pairs contain a non-empty 42 Intra session cookie."""
    return any(
        str(k or "").strip() == "_intra_42_session_production" and str(v or "").strip()
        for k, v in pairs
    )


def parse_intra_locations_json(payload: dict) -> Dict[str, float]:
    """Parse 42 Intra locations_stats.json into {YYYY-MM-DD: seconds}."""
    if not isinstance(payload, dict):
        raise ValueError("Unexpected 42 Intra location format.")
    totals: Dict[str, float] = {}
    for key, value in payload.items():
        if not isinstance(value, str):
            continue
        m = re.fullmatch(r"(\d+):([0-5]?\d):([0-5]?\d(?:\.\d+)?)", value)
        if m:
            datetime.date.fromisoformat(key)
            h, mins, secs = m.groups()
            totals[key] = int(h) * 3600.0 + int(mins) * 60.0 + float(secs)
    return totals
