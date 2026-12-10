"""
Rule-based intent classification and slot extraction.
"""


from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Optional
from .dateparse import DateMention, find_dates

NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
                "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}



LEAVE_TYPE_PATTERNS = {
    "annual": r"\b(annual|vacation|privilege|earned|pto)\b",
    "sick": r"\b(sick|medical|unwell|ill|fever|flu|cold|illness|not feeling well)\b",
    "casual": r"\b(casual|personal)\b",
}
UNSUPPORTED_TYPE = re.compile(
    r"\b(maternity|paternity|sabbatical|bereavement|marriage leave|study leave|"
    r"comp[- ]?off|compensatory|loss of pay|lop|unpaid)\b")


"""Regex"""
EMP_RE = re.compile(r"\bE\d{4}\b", re.I)
REQ_RE = re.compile(r"\bLR-\d{4}\b", re.I)
DURATION_RE = re.compile(
    r"\b(?P<n>\d{1,2}|a|an|one|two|three|four|five|six|seven|eight|nine|ten)"
    r"\s*(?:more\s+|extra\s+|additional\s+)?(?:working\s+|business\s+)?days?\b")
HALF_DAY_RE = re.compile(r"\bhalf[- ]?day\b|\bhalf of (?:the )?day\b")
REASON_RE = re.compile(r"\b(?:because(?: of)?|reason is|reason:|reason|due to)\b[:\s]*(?P<r>.+)$", re.I)
CHOICE_RE = re.compile(
    r"^\s*(?:option\s+|number\s+|no\.?\s*|#)?(?P<n>[1-9]|first|second|third)\s*(?:one)?[.)]?\s*$")
ORDINALS = {"first": 1, "second": 2, "third": 3}

AFFIRM_RE = re.compile(
    r"^\s*(yes|y|yeah|yep|yup|sure|ok|okay|confirm|confirmed|go ahead|please do|"
    r"proceed|correct|that'?s right|sounds good|do it)\b", re.I)
DENY_RE = re.compile(
    r"^\s*(no|n|nope|nah|not really|don'?t|do not|stop|wrong|incorrect)\b", re.I)


"""Intent rules list"""
INTENT_RULES: list[tuple[str, re.Pattern]] = [
    ("reset", re.compile(r"\b(start over|reset|forget it|never ?mind|abort)\b")),
    ("cancel", re.compile(r"\b(cancel|withdraw|revoke|delete)\b")),
    ("balance", re.compile(
        r"\b(balances?|how many\b[^?.]*\b(?:days?|leaves?)\b|how much leave|days? (?:left|remaining|available)|"
        r"leaves? (?:left|remaining|available)|remaining leaves?|entitle\w*|quota)\b")),
    ("list", re.compile(
        r"\b(my (?:leave )?(?:requests?|leaves|applications)|show (?:me )?(?:my )?(?:leave )?"
        r"(?:requests|history)|leave (?:status|history|requests)|status of|pending|upcoming leaves?)\b")),
    ("update", re.compile(
        r"\b(change|modify|update|reschedule|shift|postpone|prepone|extend|edit|move|"
        r"make it|instead|rather)\b")),
    ("apply", re.compile(
        r"\b(apply|take|taking|need|want|request|book|schedule|plan|planning|going|off|"
        r"leave|vacation|day off)\b")),
    ("offtopic", re.compile(
        r"\b(weather|joke|news|stocks?|movie|recipe|cricket|score|salary|payslip|hike|"
        r"promotion|lunch|restaurant|song|translate|temperature)\b")),
    ("help", re.compile(r"\b(help|what can you do|how does this work|options)\b")),
    ("thanks", re.compile(r"\b(thanks|thank you|thx|cheers)\b")),
    ("bye", re.compile(r"\b(bye|goodbye|see you|that'?s all|that is all|exit|quit)\b")),
    ("greet", re.compile(r"^\s*(hi|hello|hey|good (?:morning|afternoon|evening)|namaste)\b")),
]



@dataclass
class Extraction:
    raw: str
    intent: Optional[str] = None
    employee_id: Optional[str] = None
    request_id: Optional[str] = None
    leave_type: Optional[str] = None
    unsupported_type: Optional[str] = None
    dates: list[DateMention] = field(default_factory=list)
    duration: Optional[int] = None
    extend: bool = False
    reason: Optional[str] = None
    half_day: bool = False
    affirm: bool = False
    deny: bool = False
    choice: Optional[int] = None

    @property
    def has_leave_info(self) -> bool:
        return bool(self.dates or self.leave_type or self.duration is not None or self.extend)


def _leave_type(t: str) -> Optional[str]:
    best, best_pos = None, None
    for name, pattern in LEAVE_TYPE_PATTERNS.items():
        m = re.search(pattern, t)
        if m and (best_pos is None or m.start() < best_pos):
            best, best_pos = name, m.start()
    return best


def _duration(t: str, date_spans: list[DateMention]) -> Optional[int]:
    for m in DURATION_RE.finditer(t):
        # "10 days" must not be read from inside a date such as "10 dec"
        if any(d.start <= m.start() < d.end for d in date_spans):
            continue
        n = m["n"]
        return int(n) if n.isdigit() else NUMBER_WORDS[n]
    return None


def parse(text: str, today: date) -> Extraction:
    """Parse one user message. ``today`` anchors relative dates."""
    raw = text or ""
    t = raw.lower().strip()
    ex = Extraction(raw=raw)
    if not t:
        return ex

    if m := EMP_RE.search(raw):
        ex.employee_id = m.group(0).upper()
    if m := REQ_RE.search(raw):
        ex.request_id = m.group(0).upper()

    ex.dates = find_dates(t, today)
    ex.duration = _duration(t, ex.dates)
    ex.half_day = bool(HALF_DAY_RE.search(t))
    ex.leave_type = _leave_type(t)
    if m := UNSUPPORTED_TYPE.search(t):
        ex.unsupported_type = m.group(1)
    if m := REASON_RE.search(raw):
        reason = re.split(r"\b(?:from|starting|till|until)\b", m["r"], maxsplit=1)[0]
        ex.reason = reason.strip(" .,;!") or None
    if m := CHOICE_RE.match(t):
        ex.choice = ORDINALS.get(m["n"]) or int(m["n"])

    ex.affirm = bool(AFFIRM_RE.match(t))
    ex.deny = bool(DENY_RE.match(t))
    ex.extend = bool(re.search(r"\bextend\b", t))

    for name, pattern in INTENT_RULES:
        if pattern.search(t):
            ex.intent = name
            break
    # "I'm unwell tomorrow" / "casual leave" without an action verb
    if ex.intent is None and ex.leave_type and ex.dates:
        ex.intent = "apply"
    # a bare confirmation like "yes" or "no" carries no intent of its own
    if ex.intent in ("greet",) and (ex.affirm or ex.deny):
        ex.intent = None
    return ex
