"""
Rule-based intent classification and slot extraction.

"""


from __future__ import annotations

import re

NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
                "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


LEAVE_TYPE_PATTERNS = {
    "annual": r"\b(annual|vacation|privilege|earned|pto)\b"
}