"""Time zones by name (IANA: 'Asia/Kolkata', 'America/New_York', 'Europe/London').

AgentForge started in India, so the default is Asia/Kolkata (IST) - existing workflows keep working unchanged.
A business in the US sets 'America/Chicago' etc. on the block or in its data dictionary, and "today", working hours
and slot times are then in its own time (daylight saving included).
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_TIMEZONE = "Asia/Kolkata"


@lru_cache(maxsize=64)
def zone(name: str | None = None) -> ZoneInfo:
    key = str(name or DEFAULT_TIMEZONE).strip()
    try:
        return ZoneInfo(key)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"'{key}' is not a time zone - use a name like America/New_York or Asia/Kolkata.") from error


def is_timezone(name: str) -> bool:
    try:
        zone(name)
        return True
    except ValueError:
        return False


def now_in(name: str | None = None) -> dt.datetime:
    """Current local time in that zone, without tzinfo (the blocks work in local wall-clock time)."""
    return dt.datetime.now(zone(name)).replace(tzinfo=None)


def today_in(name: str | None = None) -> dt.date:
    return dt.datetime.now(zone(name)).date()


def to_local(moment: dt.datetime, name: str | None = None) -> dt.datetime:
    """An aware datetime -> local wall-clock time in that zone; a naive one is taken as already local."""
    return moment.astimezone(zone(name)).replace(tzinfo=None) if moment.tzinfo else moment
