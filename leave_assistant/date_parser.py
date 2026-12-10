"""
Extract date from the user text message
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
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

@dataclass
class DateParser:
    value: date
    start: int
    end: int
    role: Optional[str] = None