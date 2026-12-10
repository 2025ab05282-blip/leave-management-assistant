"""
Rule-based intent classification and slot extraction.
"""


from __future__ import annotations

import re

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