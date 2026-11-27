"""Small shared helpers: timestamps, humanised dates, slugs and type enums."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timezone

DATA_TYPES = ("string", "integer", "float", "boolean", "date", "timestamp", "json")

ISO_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(moment: datetime | None = None) -> str:
    moment = moment or utc_now()
    return moment.astimezone(timezone.utc).strftime(ISO_FORMAT)


def days_ago(days: int, *, hours: int = 0) -> str:
    return to_iso(utc_now() - _timedelta(days=days, hours=hours))


def _timedelta(days: int = 0, hours: int = 0):
    from datetime import timedelta

    return timedelta(days=days, hours=hours)


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    try:
        if text.endswith("Z"):
            return datetime.strptime(text, ISO_FORMAT).replace(tzinfo=timezone.utc)
        return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def human_date(value: str | None, fallback: str = "—") -> str:
    """'2025-03-04T09:00:00Z' -> '4 Mar 2025'."""
    parsed = parse_iso(value)
    if parsed is None:
        return fallback
    return f"{parsed.day} {parsed:%b %Y}"


def relative_time(value: str | None, fallback: str = "—") -> str:
    """Clamped relative time: never renders '-1 days ago' or 'Invalid Date'."""
    parsed = parse_iso(value)
    if parsed is None:
        return fallback
    seconds = (utc_now() - parsed).total_seconds()
    if seconds < 90:
        return "just now"
    minutes = seconds / 60
    if minutes < 60:
        return f"{int(minutes)} min ago"
    hours = minutes / 60
    if hours < 24:
        return f"{int(hours)} h ago"
    days = int(hours / 24)
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    if days < 365:
        months = max(1, round(days / 30))
        return f"{months} month{'s' if months > 1 else ''} ago"
    years = max(1, round(days / 365))
    return f"{years} year{'s' if years > 1 else ''} ago"


def today_iso_date() -> str:
    return date.today().isoformat()


def thousands(value: int | float | None) -> str:
    """4820 -> '4,820' — exact counts in tables."""
    if value is None:
        return "0"
    return f"{int(value):,}"


def compact_number(value: int | float | None) -> str:
    """1234 -> '1.2k', 1400000 -> '1.4M'. Keeps big counts readable in tables."""
    if value is None:
        return "0"
    number = float(value)
    if abs(number) >= 1_000_000:
        return f"{number / 1_000_000:.1f}M".replace(".0M", "M")
    if abs(number) >= 1_000:
        return f"{number / 1_000:.1f}k".replace(".0k", "k")
    return f"{int(number)}"


_SLUG_STRIP = re.compile(r"[^a-z0-9]+")


def slugify(value: str, fallback: str = "dataset") -> str:
    normalised = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode()
    slug = _SLUG_STRIP.sub("-", normalised.lower()).strip("-")
    return slug[:60].strip("-") or fallback


def initial(value: str) -> str:
    cleaned = (value or "").strip()
    return cleaned[0].upper() if cleaned else "M"


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    word = singular if count == 1 else (plural_form or f"{singular}s")
    return f"{count} {word}"
