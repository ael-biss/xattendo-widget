"""System loginctl and seat0 lock-state probes."""

import datetime
import getpass
import json
import os
from pathlib import Path
import re
import socket
import subprocess
from typing import Any, Dict, List, Optional, Tuple

from xattendo_widget.constants import LOCK_STATE_FILE


def parse_loginctl_timestamp(raw: str) -> float:
    """Parse loginctl Timestamp strings like 'Tue 2026-11-17 09:45:30 +00'."""
    text = raw.strip()
    match = re.match(r"^(.+?)\s+([+-]\d{2})(?::?(\d{2}))?$", text)
    if match:
        base, tz_h, tz_m = match.groups()
        tz_norm = f"{tz_h}{tz_m or '00'}"
        try:
            dt = datetime.datetime.strptime(
                f"{base} {tz_norm}", "%a %Y-%m-%d %H:%M:%S %z"
            )
            return dt.timestamp()
        except ValueError:
            pass
    res = subprocess.run(
        ["date", "-d", text, "+%s"],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    return float(res.stdout.strip())


def _query_session_props(sid: str) -> Dict[str, str]:
    try:
        res = subprocess.run(
            [
                "loginctl",
                "show-session",
                sid,
                "-p",
                "Id",
                "-p",
                "Name",
                "-p",
                "User",
                "-p",
                "Class",
                "-p",
                "Type",
                "-p",
                "State",
                "-p",
                "Active",
                "-p",
                "Timestamp",
                "-p",
                "Seat",
                "-p",
                "LockedHint",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0:
            return {}
        return dict(
            line.split("=", 1) for line in res.stdout.splitlines() if "=" in line
        )
    except (OSError, subprocess.SubprocessError):
        return {}


def get_current_x11_session() -> Optional[Dict[str, Any]]:
    """Return the active local graphical X11 session for the current user."""
    username = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
    if not username:
        try:
            username = subprocess.check_output(["whoami"], text=True, timeout=3).strip()
        except (OSError, subprocess.SubprocessError):
            return None
    uid = os.getuid()

    candidates: List[str] = []
    try:
        seat_res = subprocess.run(
            ["loginctl", "show-seat", "seat0", "-p", "ActiveSession", "--value"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if seat_res.returncode == 0 and seat_res.stdout.strip():
            candidates.append(seat_res.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass

    try:
        list_res = subprocess.run(
            ["loginctl", "list-sessions", "--no-legend"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if list_res.returncode == 0:
            for line in list_res.stdout.splitlines():
                parts = line.split()
                if (
                    len(parts) >= 3
                    and parts[2] == username
                    and parts[0] not in candidates
                ):
                    candidates.append(parts[0])
    except (OSError, subprocess.SubprocessError):
        pass

    for sid in candidates:
        props = _query_session_props(sid)
        if not props:
            continue
        if (
            props.get("Name") == username
            and props.get("User") == str(uid)
            and props.get("Class") == "user"
            and props.get("Type") == "x11"
            and props.get("State") in ("active", "online", "closing")
            and props.get("Timestamp")
        ):
            try:
                start_ts = parse_loginctl_timestamp(props["Timestamp"])
            except Exception:
                continue
            return {
                "host": socket.gethostname(),
                "session_id": props.get("Id", sid),
                "username": username,
                "uid": uid,
                "start_ts": start_ts,
                "state": props.get("State", "active"),
            }
    return None


def read_seat0_lock_state(
    username: str,
    uid: int,
    session_id: str,
    state_path: Path = Path(LOCK_STATE_FILE),
) -> Tuple[bool, List[List[Optional[float]]]]:
    """Read lock state and raw intervals from /run/42-lock/seat0.json if owned by this session."""
    if not state_path.exists():
        return (False, [])
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return (False, [])

    if data.get("username") != username or data.get("uid") != uid:
        return (False, [])
    if data.get("session") != session_id:
        return (False, [])

    cleaned: List[List[Optional[float]]] = []
    for item in data.get("intervals") or []:
        if isinstance(item, list) and len(item) == 2 and item[0] is not None:
            start = float(item[0])
            end = float(item[1]) if item[1] is not None else None
            cleaned.append([start, end])
    return (bool(data.get("locked")), cleaned)
