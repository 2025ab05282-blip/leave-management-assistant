"""
Extract date from the user text message
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12, "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7,
    "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
WEEKDAYS = {
    "monday": 0, "mon": 0, "tuesday": 1, "tues": 1, "tue": 1, "wednesday": 2,
    "wed": 2, "thursday": 3, "thurs": 3, "thur": 3, "thu": 3, "friday": 4,
    "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6,
}

_MON = "|".join(sorted(MONTHS, key=len, reverse=True))
_WD = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
_SUF = r"(?:st|nd|rd|th)?"

"""
Regular expressions for date extrations
"""

RANGE_RE = re.compile(
    rf"\b(?P<d1>\d{{1,2}}){_SUF}\s*(?:-|to|till|until|through|thru)\s*(?P<d2>\d{{1,2}}){_SUF}"
    rf"\s+(?:of\s+)?(?P<mon>{_MON})\b(?:,?\s+(?P<yr>\d{{4}}))?")

ISO_RE = re.compile(r"\b(?P<y>\d{4})-(?P<m>\d{1,2})-(?P<d>\d{1,2})\b")

SLASH_RE = re.compile(r"\b(?P<d>\d{1,2})[/-](?P<m>\d{1,2})[/-](?P<y>\d{4})\b")

DMON_RE = re.compile(
    rf"\b(?P<d>\d{{1,2}}){_SUF}\s+(?:of\s+)?(?P<mon>{_MON})\b\.?(?:,?\s+(?P<yr>\d{{4}}))?")

MOND_RE = re.compile(
    rf"\b(?P<mon>{_MON})\.?\s+(?P<d>\d{{1,2}}){_SUF}\b(?:,?\s+(?P<yr>\d{{4}}))?")

DAYNUM_RE = re.compile(r"\b(?:the\s+)?(?P<d>\d{1,2})(?:st|nd|rd|th)\b")

REL_RE = re.compile(
    r"\b(day after tomorrow|day before yesterday|tomorrow|today|yesterday)\b")
WD_RE = re.compile(rf"\b(?:(?P<q>next|this|coming|upcoming)\s+)?(?P<wd>{_WD})\b")

_START_CUE = re.compile(
    r"\b(?:from|starting|start|begin|beginning|begins)\b(?:\s+date)?\s*(?:is|on|of|to|as|:|=)?\s*$")
_END_CUE = re.compile(
    r"\b(?:till|until|through|thru|to|upto|up to|ending|end|last day)\b(?:\s+date)?"
    r"\s*(?:is|on|of|to|as|:|=)?\s*$")
# a bare "to" is an end cue only inside "X to Y"; "change it to Friday" means "move it"
_BARE_TO = re.compile(r"\bto\s*$")

@dataclass
class DateMention:
    value: date
    start: int          # character span in the (lower-cased) text
    end: int
    role: Optional[str] = None   # "start", "end" or None (no cue words)


def _safe(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _infer_year(day: int, month: int, today: date, year: Optional[int]) -> Optional[date]:
    """No explicit year: use this year unless that date is long past."""
    if year:
        return _safe(year, month, day)
    # Create a "candidate" date using the current year
    cand = _safe(today.year, month, day)
    if cand is None:
        return None
    # If that candidate date is more than ~6 months (180 days) in the past,
    # assume the user meant next year instead.
    if cand < today - timedelta(days=180):
        return _safe(today.year + 1, month, day)
    return cand

def _weekday(idx: int, qualifier: Optional[str], today: date) -> date:
    if qualifier == "next":
        monday_next = today + timedelta(days=7 - today.weekday())
        return monday_next + timedelta(days=idx)
    ahead = (idx - today.weekday()) % 7 or 7
    return today + timedelta(days=ahead)


def _day_of_month(day: int, today: date) -> Optional[date]:
    for add in (0, 1, 2):
        month = (today.month - 1 + add) % 12 + 1
        year = today.year + (today.month - 1 + add) // 12
        cand = _safe(year, month, day)
        if cand and cand >= today:
            return cand
    return None



def find_dates(text: str, today: date) -> list[DateMention]:
    """find_dates parses text to extract dates and classify whether
    each date acts as a "start", "end", or None as per a standalone boundary."""
    t = text.lower()
    raw: list[tuple[int, int, list[tuple[date, Optional[str]]]]] = []

    for m in RANGE_RE.finditer(t):
        mon = MONTHS[m["mon"]]
        yr = int(m["yr"]) if m["yr"] else None
        d1 = _infer_year(int(m["d1"]), mon, today, yr)
        d2 = _infer_year(int(m["d2"]), mon, today, yr)
        if d1 and d2:
            raw.append((m.start(), m.end(), [(d1, "start"), (d2, "end")]))
    for m in ISO_RE.finditer(t):
        d = _safe(int(m["y"]), int(m["m"]), int(m["d"]))
        if d:
            raw.append((m.start(), m.end(), [(d, None)]))
    for m in SLASH_RE.finditer(t):
        d = _safe(int(m["y"]), int(m["m"]), int(m["d"]))
        if d:
            raw.append((m.start(), m.end(), [(d, None)]))
    for rx in (DMON_RE, MOND_RE):
        for m in rx.finditer(t):
            yr = int(m["yr"]) if m["yr"] else None
            d = _infer_year(int(m["d"]), MONTHS[m["mon"]], today, yr)
            if d:
                raw.append((m.start(), m.end(), [(d, None)]))
    for m in DAYNUM_RE.finditer(t):
        d = _day_of_month(int(m["d"]), today)
        if d:
            raw.append((m.start(), m.end(), [(d, None)]))
    offsets = {"day after tomorrow": 2, "day before yesterday": -2,
               "tomorrow": 1, "today": 0, "yesterday": -1}
    for m in REL_RE.finditer(t):
        raw.append((m.start(), m.end(), [(today + timedelta(days=offsets[m[1]]), None)]))
    for m in WD_RE.finditer(t):
        raw.append((m.start(), m.end(),
                    [(_weekday(WEEKDAYS[m["wd"]], m["q"], today), None)]))

    # keep non-overlapping matches, preferring earlier / longer ones
    raw.sort(key=lambda r: (r[0], -(r[1] - r[0])))
    kept, last_end = [], -1
    for s, e, items in raw:
        if s >= last_end:
            kept.append((s, e, items))
            last_end = e

    mentions: list[DateMention] = []
    prev_end = 0
    for s, e, items in kept:
        prefix = t[prev_end:s][-30:]
        for value, role in items:
            if role is None:
                if _START_CUE.search(prefix):
                    role = "start"
                elif _END_CUE.search(prefix) and (mentions or not _BARE_TO.search(prefix)
                                                  or re.search(r"\b(?:end|ending)\b.*\bto\s*$", prefix)):
                    role = "end"
            mentions.append(DateMention(value, s, e, role))
        prev_end = e
    return mentions