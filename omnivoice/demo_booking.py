"""Grounded speech conveniences for the uniquely marked synthetic demo tenant."""

import re
from datetime import date, datetime, timedelta

from .demo_fixture import ZONE

MONTHS = {name.casefold(): number for number, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), 1
)}
WEEKDAYS = {name.casefold(): number for number, name in enumerate(
    ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
)}


def availability_arguments(text: str, *, today: date | None = None) -> dict | None:
    """Recognize bounded date language; never infer an unsupported business slot."""
    lower = text.casefold().strip()
    if not (
        ("demo" in lower and ("slot" in lower or "availability" in lower))
        or ("slot" in lower and ("available" in lower or "open" in lower))
        or any(day in lower for day in WEEKDAYS) and "afternoon" in lower
    ):
        return None
    today = today or datetime.now(ZONE).date()
    arguments = {}
    if "tomorrow" in lower:
        selected = today + timedelta(days=1)
    else:
        explicit = re.search(
            r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b",
            lower,
        )
        if explicit:
            try:
                selected = date(int(explicit.group(3) or today.year),
                                MONTHS[explicit.group(1)], int(explicit.group(2)))
            except ValueError:
                return {"date": "invalid"}
        else:
            weekday = next((number for name, number in WEEKDAYS.items()
                            if re.search(rf"\b{name}\b", lower)), None)
            selected = today + timedelta(days=(weekday - today.weekday()) % 7) if weekday is not None else None
    if selected:
        arguments["date"] = selected.isoformat()
    for preference in ("morning", "afternoon", "evening"):
        if preference in lower:
            arguments["time_preference"] = preference
            break
    return arguments


def booking_clock(text: str) -> tuple[int, int] | None:
    lower = text.casefold()
    if not re.search(r"\b(?:book|schedule|reserve)\b", lower):
        return None
    spoken_hours = {
        "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
        "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12",
    }
    lower = re.sub(
        r"\b(" + "|".join(spoken_hours) + r")\b(?=\s*(?:a\.?m\.?|p\.?m\.?))",
        lambda match: spoken_hours[match.group(1)], lower,
    )
    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b", lower)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2) or 0)
    if hour not in range(1, 13) or minute not in range(60):
        return None
    return (hour % 12 + (12 if match.group(3).startswith("p") else 0), minute)


def matching_offered_slots(text: str, rows: list[dict]) -> list[dict]:
    clock = booking_clock(text)
    if clock is None:
        return []
    return [row for row in rows if (
        datetime.fromisoformat(row["start_at"]).astimezone(ZONE).hour,
        datetime.fromisoformat(row["start_at"]).astimezone(ZONE).minute,
    ) == clock]


def spoken_slots(rows: list[dict]) -> str:
    """Compose speech solely from successful tool rows, never from a guessed date."""
    if not rows:
        return "I couldn't find an available demo slot for that time."
    groups = {}
    for row in rows[:3]:
        start = datetime.fromisoformat(row["start_at"]).astimezone(ZONE)
        label = f"{start:%A}, {start:%B} {start.day}"
        clock = f"{start.hour % 12 or 12}{':' + format(start.minute, '02d') if start.minute else ''} "
        clock += "AM" if start.hour < 12 else "PM"
        groups.setdefault(label, []).append(clock)
    offered = [f"{day} at {' and '.join(times)}" for day, times in groups.items()]
    return "I have " + ", and ".join(offered) + " available. Which time works for you?"
