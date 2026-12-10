"""Synthetic HR data (Member 3). No real people, IDs or credentials."""
from datetime import date

EMPLOYEES = {
    "E1001": {"id": "E1001", "name": "Aarav Mehta", "manager": "Neha Kapoor"},
    "E1002": {"id": "E1002", "name": "Priya Nair", "manager": "Neha Kapoor"},
    "E1003": {"id": "E1003", "name": "Rohan Das", "manager": "Vikram Rao"},
    "E1004": {"id": "E1004", "name": "Sara Khan", "manager": "Vikram Rao"},
}

# Days currently available per leave type (pending requests are already held).
BALANCES = {
    "E1001": {"annual": 18, "sick": 8, "casual": 5},
    "E1002": {"annual": 12, "sick": 6, "casual": 2},
    "E1003": {"annual": 1, "sick": 3, "casual": 0},   # deliberately low
    "E1004": {"annual": 20, "sick": 10, "casual": 6},
}

HOLIDAYS = {
    date(2026, 12, 25): "Christmas Day",
    date(2027, 1, 1): "New Year's Day",
    date(2027, 1, 26): "Republic Day",
    date(2027, 3, 22): "Holi",
}

# Leave policy per type (checked in policy.py).
POLICY = {
    "annual": {"min_notice_days": 2, "max_consecutive": 10, "max_backdate_days": 0},
    "casual": {"min_notice_days": 0, "max_consecutive": 3, "max_backdate_days": 0},
    "sick": {"min_notice_days": 0, "max_consecutive": 10, "max_backdate_days": 7},
}

LEAVE_LABELS = {"annual": "Annual leave", "sick": "Sick leave", "casual": "Casual leave"}

# Existing requests (status APPROVED / PENDING / CANCELLED).
REQUESTS = [
    {"id": "LR-1001", "employee_id": "E1001", "leave_type": "annual",
     "start": date(2026, 12, 14), "end": date(2026, 12, 15), "days": 2,
     "status": "APPROVED", "reason": "Family visit"},
    {"id": "LR-1002", "employee_id": "E1001", "leave_type": "casual",
     "start": date(2027, 1, 11), "end": date(2027, 1, 11), "days": 1,
     "status": "PENDING", "reason": None},
    {"id": "LR-1003", "employee_id": "E1002", "leave_type": "annual",
     "start": date(2026, 12, 21), "end": date(2026, 12, 23), "days": 3,
     "status": "PENDING", "reason": None},
]
FIRST_NEW_REQUEST_NUMBER = 2001
