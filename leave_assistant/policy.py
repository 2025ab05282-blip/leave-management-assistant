"""Leave-policy validation (Member 3).

``validate_leave`` checks one (type, start, end) combination against the
company rules and the mock back-end, and returns *all* problems found as
:class:`Issue` objects. The dialogue manager re-runs it after every change,
which is how a correction re-checks everything that depended on it.

``Issue.field`` says what the user must change:
``start_date`` / ``end_date`` -> that single value is invalid;
``dates`` -> the combination is invalid (length, overlap, balance).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from .data import POLICY
from .services import MockLeaveService


@dataclass
class Issue:
    code: str
    field: str
    data: dict = field(default_factory=dict)


def validate_leave(svc: MockLeaveService, employee_id: str, leave_type: Optional[str],
                   start: date, end: Optional[date], today: date,
                   exclude_request_id: Optional[str] = None) -> list[Issue]:
    """Validate a leave. ``end=None`` runs only the start-date checks."""
    issues: list[Issue] = []
    rules = POLICY.get(leave_type or "")

    if end is not None and end < start:
        issues.append(Issue("end_before_start", "end_date", {"start": start, "end": end}))
    if not svc.is_working_day(start):
        reason = svc.holiday_name(start) or "a weekend"
        issues.append(Issue("non_working_start", "start_date", {"date": start, "reason": reason}))
    if end is not None and end >= start and not svc.is_working_day(end):
        reason = svc.holiday_name(end) or "a weekend"
        issues.append(Issue("non_working_end", "end_date", {"date": end, "reason": reason}))

    if rules:
        earliest = today - timedelta(days=rules["max_backdate_days"])
        if start < earliest:
            issues.append(Issue("past_date", "start_date",
                                {"date": start, "backdate": rules["max_backdate_days"],
                                 "leave_type": leave_type}))
        elif rules["min_notice_days"] and start < today + timedelta(days=rules["min_notice_days"]):
            issues.append(Issue("short_notice", "start_date",
                                {"date": start, "notice": rules["min_notice_days"],
                                 "leave_type": leave_type}))

    if end is None or end < start or issues or rules is None:
        return issues

    days = len(svc.working_days(start, end))
    if days > rules["max_consecutive"]:
        issues.append(Issue("too_long", "dates", {"days": days, "max": rules["max_consecutive"],
                                                  "leave_type": leave_type}))
    for r in svc.find_overlaps(employee_id, start, end, exclude_request_id):
        issues.append(Issue("overlap", "dates", {"request": r}))
        break
    available = svc.available(employee_id, leave_type, exclude_request_id)
    if days > available:
        issues.append(Issue("insufficient_balance", "dates",
                            {"needed": days, "available": available, "leave_type": leave_type}))
    return issues
