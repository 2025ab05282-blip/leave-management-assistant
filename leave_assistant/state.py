"""Dialogue state (Member 2).

Everything the assistant remembers between turns lives in one
:class:`DialogueState`. ``reset_draft`` clears the in-progress task but keeps
who the user is and the last request they touched, so "cancel it" or
"make it Friday instead" still resolve after a submission.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional


@dataclass
class DialogueState:
    # long-lived
    employee_id: Optional[str] = None
    employee_name: Optional[str] = None
    last_request_id: Optional[str] = None
    history: list[tuple[str, str]] = field(default_factory=list)

    # current task ("draft")
    mode: Optional[str] = None            # apply | update | cancel | None
    stage: str = "idle"                   # idle | collecting | confirming
    expecting: Optional[str] = None       # slot the last question asked for
    leave_type: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    length: Optional[int] = None          # working days; lets "Friday instead" keep the length
    reason: Optional[str] = None
    target_request_id: Optional[str] = None
    original: Optional[dict] = None       # request as it was before an update

    # parked input while we ask a clarifying question
    pending_ext: Any = None
    candidates: list[str] = field(default_factory=list)

    def reset_draft(self) -> None:
        self.mode = None
        self.stage = "idle"
        self.expecting = None
        self.leave_type = self.start_date = self.end_date = None
        self.length = self.reason = None
        self.target_request_id = self.original = None
        self.pending_ext = None
        self.candidates = []

    def snapshot(self) -> dict:
        """Plain-dict view for the ``/state`` debug command and tests."""
        return {
            "employee_id": self.employee_id, "mode": self.mode, "stage": self.stage,
            "expecting": self.expecting, "leave_type": self.leave_type,
            "start_date": str(self.start_date) if self.start_date else None,
            "end_date": str(self.end_date) if self.end_date else None,
            "length": self.length, "reason": self.reason,
            "target_request_id": self.target_request_id,
            "last_request_id": self.last_request_id,
        }
