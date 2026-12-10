"""Mock HR back-end (Member 3).

Offers *lookup* calls (employee, balance, requests, calendar) and *write*
calls (submit, update, cancel). Every call can be made to fail with
:class:`ServiceError` via :meth:`MockLeaveService.inject_failures`, which is
how the dialogue layer's service-error handling is tested.
"""
from __future__ import annotations

import copy
from datetime import date, timedelta
from typing import Optional

from . import data


class ServiceError(Exception):
    """The back-end could not complete the call."""


class MockLeaveService:
    def __init__(self, today: Optional[date] = None):
        self.today = today or date.today()
        self._employees = copy.deepcopy(data.EMPLOYEES)
        self._balances = copy.deepcopy(data.BALANCES)
        self._requests = {r["id"]: dict(r) for r in copy.deepcopy(data.REQUESTS)}
        self._holidays = dict(data.HOLIDAYS)
        self._next_no = data.FIRST_NEW_REQUEST_NUMBER
        self._fail = 0

    # ---- failure injection -------------------------------------------------
    def inject_failures(self, n: int = 1) -> None:
        """Make the next ``n`` service calls raise ServiceError."""
        self._fail = n

    def _tick(self) -> None:
        if self._fail > 0:
            self._fail -= 1
            raise ServiceError("The HR system is temporarily unavailable.")

    # ---- calendar helpers (pure; never fail) ---------------------------------
    def holiday_name(self, d: date) -> Optional[str]:
        return self._holidays.get(d)

    def is_working_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self._holidays

    def working_days(self, start: date, end: date) -> list[date]:
        days, d = [], start
        while d <= end:
            if self.is_working_day(d):
                days.append(d)
            d += timedelta(days=1)
        return days

    def add_working_days(self, start: date, n: int) -> date:
        """Last day of an ``n``-working-day leave beginning on/after ``start``."""
        d, count = start, 0
        while True:
            if self.is_working_day(d):
                count += 1
                if count == max(n, 1):
                    return d
            d += timedelta(days=1)

    # ---- lookups -------------------------------------------------------------
    def get_employee(self, employee_id: str) -> Optional[dict]:
        self._tick()
        e = self._employees.get(employee_id)
        return dict(e) if e else None

    def get_balances(self, employee_id: str) -> dict:
        self._tick()
        return dict(self._balances.get(employee_id, {}))

    def get_request(self, request_id: str, employee_id: Optional[str] = None) -> Optional[dict]:
        self._tick()
        r = self._requests.get(request_id)
        if r is None or (employee_id and r["employee_id"] != employee_id):
            return None
        return dict(r)

    def list_requests(self, employee_id: str, include_cancelled: bool = False) -> list[dict]:
        self._tick()
        out = [dict(r) for r in self._requests.values()
               if r["employee_id"] == employee_id
               and (include_cancelled or r["status"] != "CANCELLED")]
        return sorted(out, key=lambda r: r["start"])

    def find_overlaps(self, employee_id: str, start: date, end: date,
                      exclude_request_id: Optional[str] = None) -> list[dict]:
        return [r for r in self.list_requests(employee_id)
                if r["id"] != exclude_request_id and r["start"] <= end and start <= r["end"]]

    def available(self, employee_id: str, leave_type: str,
                  exclude_request_id: Optional[str] = None) -> int:
        """Balance, counting back the days held by ``exclude_request_id``."""
        self._tick()
        bal = self._balances.get(employee_id, {}).get(leave_type, 0)
        r = self._requests.get(exclude_request_id) if exclude_request_id else None
        if (r and r["employee_id"] == employee_id and r["leave_type"] == leave_type
                and r["status"] != "CANCELLED"):
            bal += r["days"]
        return bal

    # ---- writes --------------------------------------------------------------
    def submit_leave(self, employee_id: str, leave_type: str, start: date, end: date,
                     reason: Optional[str] = None) -> dict:
        self._tick()
        days = len(self.working_days(start, end))
        if days < 1:
            raise ServiceError("The selected dates contain no working days.")
        if self._balances[employee_id][leave_type] < days:
            raise ServiceError("Insufficient leave balance at submission time.")
        req = {"id": f"LR-{self._next_no}", "employee_id": employee_id,
               "leave_type": leave_type, "start": start, "end": end, "days": days,
               "status": "PENDING", "reason": reason}
        self._next_no += 1
        self._balances[employee_id][leave_type] -= days
        self._requests[req["id"]] = req
        return dict(req)

    def update_leave(self, request_id: str, start: date, end: date) -> dict:
        self._tick()
        r = self._requests.get(request_id)
        if r is None or r["status"] == "CANCELLED":
            raise ServiceError(f"Request {request_id} was not found or is cancelled.")
        days = len(self.working_days(start, end))
        if days < 1:
            raise ServiceError("The selected dates contain no working days.")
        bal = self._balances[r["employee_id"]]
        if bal[r["leave_type"]] + r["days"] < days:
            raise ServiceError("Insufficient leave balance for the new dates.")
        bal[r["leave_type"]] += r["days"] - days
        r.update(start=start, end=end, days=days, status="PENDING")
        return dict(r)

    def cancel_leave(self, request_id: str) -> dict:
        self._tick()
        r = self._requests.get(request_id)
        if r is None or r["status"] == "CANCELLED":
            raise ServiceError(f"Request {request_id} was not found or is already cancelled.")
        if r["start"] < self.today:
            raise ServiceError("Leave that has already started cannot be cancelled here.")
        self._balances[r["employee_id"]][r["leave_type"]] += r["days"]
        r["status"] = "CANCELLED"
        return dict(r)
