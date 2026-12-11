"""#11 Schedule & book - exact calendar maths, no AI (AI models are unreliable at overlaps, hours and holidays).

  find_slots      free slots of a given length per resource (doctor, technician, driver, machine ...) from the existing
                  bookings, working hours, breaks, holidays and a buffer between bookings
  plan_bookings   fits a list of requests (duration, earliest start, deadline, optional resource) into those free
                  slots without overlaps -> a booking PLAN + what could not fit and why

It proposes; it never writes to a calendar. Booking for real comes after approval (Update records / calendar block).
Times are local to the block's `timezone` (IANA name, default Asia/Kolkata); times carrying another offset
(e.g. ...Z or -05:00) are converted to it. Daylight saving is handled by the time zone database.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from .data_blocks import parse_date, rows_from
from .timezones import DEFAULT_TIMEZONE, now_in, to_local, today_in

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DEFAULT_HOURS = {day: [["09:00", "18:00"]] for day in DAYS[:6]}  # Mon-Sat, common in India
MAX_DAYS = 92
MAX_SLOTS = 500
Interval = tuple[dt.datetime, dt.datetime]


def parse_datetime(value: Any, timezone: str | None = None) -> dt.datetime | None:
    """'2026-11-16T10:00:00+05:30', '2026-11-16 10:00', '16/11/2026 10:00' -> naive local time in `timezone`.

    'now' = the current time there (handy for not_before)."""
    if isinstance(value, str) and value.strip().lower() == "now":
        return now_in(timezone)
    if isinstance(value, dt.datetime):
        moment = value
    elif value is None or str(value).strip() == "":
        return None
    else:
        text = str(value).strip().replace("Z", "+00:00")
        moment = None
        try:
            moment = dt.datetime.fromisoformat(text)
        except ValueError:
            for fmt in ("%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M", "%d/%m/%Y %I:%M %p", "%Y-%m-%d %I:%M %p"):
                try:
                    moment = dt.datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
        if moment is None:
            return None
    return to_local(moment, timezone)


def _clock(text: str) -> dt.time:
    try:
        return dt.time.fromisoformat(str(text).strip())
    except ValueError as error:
        raise ValueError(f"'{text}' is not a time like 09:30.") from error


def _windows(day: dt.date, hours: dict[str, Any], breaks: list[list[str]], holidays: set[dt.date]) -> list[Interval]:
    """Open working time on one day, minus breaks (e.g. lunch)."""
    if day in holidays:
        return []
    open_: list[Interval] = []
    for start, end in hours.get(DAYS[day.weekday()], []) or []:
        open_.append((dt.datetime.combine(day, _clock(start)), dt.datetime.combine(day, _clock(end))))
    for start, end in breaks or []:
        cut = (dt.datetime.combine(day, _clock(start)), dt.datetime.combine(day, _clock(end)))
        open_ = _subtract(open_, [cut])
    return open_


def _subtract(free: list[Interval], busy: list[Interval]) -> list[Interval]:
    result = []
    for start, end in free:
        pieces = [(start, end)]
        for b_start, b_end in busy:
            next_pieces = []
            for p_start, p_end in pieces:
                if b_end <= p_start or b_start >= p_end:
                    next_pieces.append((p_start, p_end))
                    continue
                if b_start > p_start:
                    next_pieces.append((p_start, b_start))
                if b_end < p_end:
                    next_pieces.append((b_end, p_end))
            pieces = next_pieces
        result += pieces
    return [p for p in result if p[1] > p[0]]


def _busy_by_resource(busy_rows: Any, start_field: str, end_field: str, resource_field: str | None,
                      buffer: dt.timedelta, timezone: str | None = None) -> tuple[dict[str, list[Interval]], list[str]]:
    busy: dict[str, list[Interval]] = {}
    problems = []
    for index, row in enumerate(rows_from(busy_rows) if busy_rows not in (None, "", []) else [], 1):
        start, end = parse_datetime(row.get(start_field), timezone), parse_datetime(row.get(end_field), timezone)
        if start is None or end is None or end <= start:
            problems.append(f"booking {index}: start/end missing or wrong ({row.get(start_field)} - {row.get(end_field)})")
            continue
        key = str(row.get(resource_field)) if resource_field else "*"
        busy.setdefault(key, []).append((start - buffer, end + buffer))
    return busy, problems


def _settings(config: dict[str, Any]):
    start_day = parse_date(config.get("from")) or today_in(config.get("timezone"))
    days = int(config.get("days") or 7)
    if not 1 <= days <= MAX_DAYS:
        raise ValueError(f"days must be between 1 and {MAX_DAYS}.")
    hours = config.get("working_hours") or DEFAULT_HOURS
    unknown = set(hours) - set(DAYS)
    if unknown:
        raise ValueError(f"working_hours keys must be days: {', '.join(DAYS)} (got {sorted(unknown)}).")
    holidays = {d for d in (parse_date(h) for h in config.get("holidays") or []) if d}
    return start_day, days, hours, list(config.get("breaks") or []), holidays


def free_time(config: dict[str, Any], resources: list[str], busy: dict[str, list[Interval]]) -> dict[str, list[Interval]]:
    start_day, days, hours, breaks, holidays = _settings(config)
    not_before = parse_datetime(config.get("not_before"), config.get("timezone"))  # "now": no slots in the past
    shared = busy.get("*", [])
    free: dict[str, list[Interval]] = {}
    for resource in resources:
        windows = []
        for offset in range(days):
            windows += _windows(start_day + dt.timedelta(days=offset), hours, breaks, holidays)
        windows = _subtract(windows, busy.get(resource, []) + (shared if resource != "*" else []))
        if not_before:
            windows = _subtract(windows, [(dt.datetime.min, not_before)])
        free[resource] = sorted(windows)
    return free


def _resources(config: dict[str, Any], busy: dict[str, list[Interval]]) -> list[str]:
    listed = [str(r) for r in config.get("resources") or []]
    if listed:
        return listed
    named = sorted(k for k in busy if k != "*")
    return named or ["*"]


def _on_grid(moment: dt.datetime, step: dt.timedelta) -> dt.datetime:
    """Round UP to the next multiple of `step` counted from midnight (15:47 with 30 min -> 16:00)."""
    midnight = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    steps = -(-(moment - midnight) // step)  # ceiling division
    return midnight + steps * step


def find_slots(config: dict[str, Any]) -> dict[str, Any]:
    """config: busy_rows, start_field, end_field, resource_field, resources, duration_minutes, from, days,
    working_hours, breaks, holidays, buffer_minutes, step_minutes, max_slots, not_before."""
    duration = dt.timedelta(minutes=int(config.get("duration_minutes") or 30))
    step = dt.timedelta(minutes=int(config.get("step_minutes") or 30))
    buffer = dt.timedelta(minutes=int(config.get("buffer_minutes") or 0))
    limit = min(int(config.get("max_slots") or 50), MAX_SLOTS)
    timezone = config.get("timezone") or DEFAULT_TIMEZONE
    busy, problems = _busy_by_resource(config.get("busy_rows"), config.get("start_field") or "start",
                                       config.get("end_field") or "end", config.get("resource_field"), buffer, timezone)
    slots = []
    for resource, windows in free_time(config, _resources(config, busy), busy).items():
        for start, end in windows:
            moment = _on_grid(start, step)   # offer times like 16:00 / 16:30, not 15:47
            while moment + duration <= end and len(slots) < limit * 10:
                slots.append({"resource": None if resource == "*" else resource, "start": moment.isoformat(timespec="minutes"),
                              "end": (moment + duration).isoformat(timespec="minutes"), "day": DAYS[moment.weekday()]})
                moment += step
    slots.sort(key=lambda s: (s["start"], s["resource"] or ""))
    slots = slots[:limit]
    first = f", first {slots[0]['start'].replace('T', ' ')}" + (f" ({slots[0]['resource']})" if slots[0]["resource"] else "") if slots else ""
    return {"rows": slots, "slot_count": len(slots), "problems": problems, "timezone": timezone,
            "text": f"{len(slots)} free {int(duration.total_seconds() // 60)}-minute slots{first}" if slots
            else "No free slot in that period - widen the dates or working hours."}


def plan_bookings(config: dict[str, Any]) -> dict[str, Any]:
    """Fits requests into free time, earliest deadline first, earliest start first, no overlaps.

    Extra config: requests (rows), id_field, duration_field, resource_field_in_request, earliest_field, deadline_field."""
    buffer = dt.timedelta(minutes=int(config.get("buffer_minutes") or 0))
    step = dt.timedelta(minutes=int(config.get("step_minutes") or 30))
    timezone = config.get("timezone") or DEFAULT_TIMEZONE
    busy, problems = _busy_by_resource(config.get("busy_rows"), config.get("start_field") or "start",
                                       config.get("end_field") or "end", config.get("resource_field"), buffer, timezone)
    resources = _resources(config, busy)
    free = free_time(config, resources, busy)
    requests = rows_from(config.get("requests"))
    id_field = config.get("id_field") or "id"
    default_minutes = int(config.get("duration_minutes") or 30)
    far = dt.datetime.max - dt.timedelta(days=1)

    def deadline_of(row):
        return parse_datetime(row.get(config.get("deadline_field")), timezone) if config.get("deadline_field") else None

    order = sorted(enumerate(requests), key=lambda pair: (deadline_of(pair[1]) or far, pair[0]))
    plan, unscheduled = [], []
    for _, row in order:
        minutes = row.get(config.get("duration_field")) if config.get("duration_field") else None
        duration = dt.timedelta(minutes=int(minutes or default_minutes))
        earliest = parse_datetime(row.get(config.get("earliest_field")), timezone) if config.get("earliest_field") else None
        deadline = deadline_of(row)
        wanted = row.get(config.get("resource_field_in_request")) if config.get("resource_field_in_request") else None
        candidates = [str(wanted)] if wanted not in (None, "") else resources
        best = None
        for resource in candidates:
            for start, end in free.get(resource, []):
                begin = _on_grid(max(start, earliest) if earliest else start, step)
                if begin + duration <= end and (deadline is None or begin + duration <= deadline):
                    if best is None or begin < best[1]:
                        best = (resource, begin)
                    break
        if best is None:
            reason = ("unknown resource" if wanted not in (None, "") and str(wanted) not in free
                      else "no free time before the deadline" if deadline else "no free time in the period")
            unscheduled.append({"id": row.get(id_field), "reason": reason})
            continue
        resource, begin = best
        booked = (begin, begin + duration)
        free[resource] = sorted(_subtract(free[resource], [(booked[0] - buffer, booked[1] + buffer)]))
        plan.append({"id": row.get(id_field), "resource": None if resource == "*" else resource,
                     "start": booked[0].isoformat(timespec="minutes"), "end": booked[1].isoformat(timespec="minutes")})
    plan.sort(key=lambda p: (p["start"], p["resource"] or ""))
    return {"rows": plan, "booked": len(plan), "unscheduled": unscheduled, "problems": problems, "timezone": timezone,
            "status": "proposal - needs approval before booking",
            "text": f"{len(plan)} of {len(requests)} requests fit" + (f"; {len(unscheduled)} could not be scheduled"
                                                                      if unscheduled else "")}
