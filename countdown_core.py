"""Core countdown parsing, validation, calculation, and persistence logic.

Uses only Python standard library modules.
"""

from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
import re
from typing import List, Optional
import uuid

MAX_DISPLAY_DAYS = 9999

_DATE_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_TIME_24_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
_TIME_12_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([APap][Mm])$")


class CountdownValidationError(ValueError):
    """Raised when user input for an event is missing, malformed, or overflows."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


@dataclass
class CountdownEvent:
    """Represents a user-defined countdown event."""

    id: str
    name: str
    target_iso: str
    created_at_iso: str
    alerted: bool = False

    @property
    def target_datetime(self) -> datetime:
        return datetime.fromisoformat(self.target_iso)

    @classmethod
    def create(
        cls,
        name: str,
        date_str: str,
        time_str: str = "",
        now: Optional[datetime] = None,
    ) -> "CountdownEvent":
        cleaned_name = validate_event_name(name)
        target_dt = parse_event_datetime(date_str, time_str, now=now)
        ref_now = now if now is not None else datetime.now()
        return cls(
            id=uuid.uuid4().hex[:12],
            name=cleaned_name,
            target_iso=target_dt.isoformat(timespec="seconds"),
            created_at_iso=ref_now.replace(microsecond=0).isoformat(timespec="seconds"),
            alerted=False,
        )


@dataclass(frozen=True)
class CountdownBreakdown:
    """Remaining time components for an event."""

    total_seconds: int
    days: int
    hours: int
    minutes: int
    seconds: int
    months: int
    month_days: int
    reached: bool
    overflow: bool


def validate_event_name(name: str) -> str:
    """Validate that the event name is non-empty after trimming whitespace."""
    cleaned = name.strip()
    if not cleaned:
        raise CountdownValidationError("name", "Warning: Event name cannot be blank.")
    return cleaned


def _parse_date(date_str: str) -> date:
    """Parse a date string in YYYY-MM-DD format."""
    cleaned = date_str.strip()
    if not cleaned:
        raise CountdownValidationError(
            "date", "Warning: Event date is required (use YYYY-MM-DD)."
        )

    match = _DATE_RE.match(cleaned)
    if not match:
        raise CountdownValidationError(
            "date",
            "Warning: Invalid date format. Enter YYYY-MM-DD (e.g., 2027-01-01).",
        )

    year, month, day = (int(part) for part in match.groups())
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise CountdownValidationError(
            "date", f"Warning: Invalid calendar date '{cleaned}' ({exc})."
        ) from exc


def _parse_time(time_str: str) -> tuple[int, int, int]:
    """Parse an optional time string; blank defaults to midnight (00:00:00)."""
    cleaned = time_str.strip()
    if not cleaned:
        return (0, 0, 0)

    match_12 = _TIME_12_RE.match(cleaned)
    if match_12:
        hour = int(match_12.group(1))
        minute = int(match_12.group(2))
        second = int(match_12.group(3) or 0)
        meridiem = match_12.group(4).upper()
        if not (1 <= hour <= 12 and 0 <= minute <= 59 and 0 <= second <= 59):
            raise CountdownValidationError(
                "time",
                "Warning: Invalid 12-hour time. Use HH:MM AM/PM (e.g., 08:30 PM).",
            )
        if meridiem == "AM":
            hour = 0 if hour == 12 else hour
        else:
            hour = 12 if hour == 12 else hour + 12
        return (hour, minute, second)

    match_24 = _TIME_24_RE.match(cleaned)
    if match_24:
        hour = int(match_24.group(1))
        minute = int(match_24.group(2))
        second = int(match_24.group(3) or 0)
        if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
            raise CountdownValidationError(
                "time",
                "Warning: Invalid 24-hour time. Hours must be 00-23, minutes/seconds 00-59.",
            )
        return (hour, minute, second)

    raise CountdownValidationError(
        "time",
        "Warning: Invalid time format. Use HH:MM, HH:MM:SS, or HH:MM AM/PM (or leave blank for midnight).",
    )


def parse_event_datetime(
    date_str: str,
    time_str: str = "",
    now: Optional[datetime] = None,
) -> datetime:
    """Parse and validate event date/time against current time and display precision."""
    event_date = _parse_date(date_str)
    hour, minute, second = _parse_time(time_str)

    try:
        target = datetime(
            event_date.year,
            event_date.month,
            event_date.day,
            hour,
            minute,
            second,
        )
    except (ValueError, OverflowError) as exc:
        raise CountdownValidationError(
            "overflow", f"Warning: Event date/time overflows supported range ({exc})."
        ) from exc

    ref_now = now if now is not None else datetime.now()
    if target <= ref_now:
        raise CountdownValidationError(
            "date",
            "Warning: Event date and time must be in the future (local time).",
        )

    breakdown = compute_countdown(target, now=ref_now)
    if breakdown.overflow:
        raise CountdownValidationError(
            "overflow",
            f"Warning: Time until event ({breakdown.days} days) overflows the "
            f"timer's maximum precision of {MAX_DISPLAY_DAYS} days.",
        )

    return target


def _calendar_months_and_days(start_date: date, end_date: date) -> tuple[int, int]:
    """Compute whole calendar months and remaining days between two dates."""
    if end_date <= start_date:
        return (0, 0)

    months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month)
    if end_date.day < start_date.day:
        months -= 1

    anchor_year = start_date.year + (start_date.month - 1 + months) // 12
    anchor_month = (start_date.month - 1 + months) % 12 + 1
    max_day = calendar.monthrange(anchor_year, anchor_month)[1]
    anchor_date = date(anchor_year, anchor_month, min(start_date.day, max_day))
    remaining_days = (end_date - anchor_date).days
    return (months, remaining_days)


def compute_countdown(
    target: datetime,
    now: Optional[datetime] = None,
) -> CountdownBreakdown:
    """Compute remaining days/hours/minutes/seconds and calendar months/days."""
    ref_now = now if now is not None else datetime.now()
    delta = target - ref_now

    if delta <= timedelta(0):
        return CountdownBreakdown(
            total_seconds=0,
            days=0,
            hours=0,
            minutes=0,
            seconds=0,
            months=0,
            month_days=0,
            reached=True,
            overflow=False,
        )

    total_seconds = int(math.ceil(delta.total_seconds()))
    days, rem = divmod(total_seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)

    effective_now = target - timedelta(seconds=total_seconds)
    target_sod = target.hour * 3600 + target.minute * 60 + target.second
    now_sod = (
        effective_now.hour * 3600 + effective_now.minute * 60 + effective_now.second
    )
    if target_sod >= now_sod:
        end_date = target.date()
    else:
        end_date = target.date() - timedelta(days=1)

    months, month_days = _calendar_months_and_days(effective_now.date(), end_date)

    return CountdownBreakdown(
        total_seconds=total_seconds,
        days=days,
        hours=hours,
        minutes=minutes,
        seconds=seconds,
        months=months,
        month_days=month_days,
        reached=False,
        overflow=days > MAX_DISPLAY_DAYS,
    )


class EventStore:
    """JSON file persistence for countdown events across sessions."""

    def __init__(self, file_path: Optional[Path] = None) -> None:
        self.file_path = (
            Path(file_path)
            if file_path is not None
            else Path(__file__).resolve().parent / "events.json"
        )

    def load(self) -> List[CountdownEvent]:
        """Load saved events from disk; return empty list if none or malformed."""
        if not self.file_path.exists():
            return []
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

        if not isinstance(raw, list):
            return []

        events: List[CountdownEvent] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                event = CountdownEvent(
                    id=str(item["id"]),
                    name=str(item["name"]),
                    target_iso=str(item["target_iso"]),
                    created_at_iso=str(item.get("created_at_iso", "")),
                    alerted=bool(item.get("alerted", False)),
                )
                # Verify target_iso parses cleanly as a datetime.
                _ = event.target_datetime
                events.append(event)
            except (KeyError, ValueError, TypeError):
                continue
        return events

    def save(self, events: List[CountdownEvent]) -> None:
        """Persist the list of events to disk."""
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(ev) for ev in events]
        self.file_path.write_text(
            json.dumps(payload, indent=2) + "\n",
            encoding="utf-8",
        )
