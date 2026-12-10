"""Response generation (Member 4).

All user-facing text lives here so wording can change without touching logic.
Rule for this module: a "done" message (``submitted``, ``updated``,
``cancelled``) is only ever built from the dict a back-end call actually
returned, so the assistant can never claim an action it did not perform.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from .data import LEAVE_LABELS


def fmt_date(d: date) -> str:
    return d.strftime("%a, %d %b %Y")


def label(leave_type: str) -> str:
    return LEAVE_LABELS.get(leave_type, leave_type.title())


def fmt_range(start: date, end: date) -> str:
    return fmt_date(start) if start == end else f"{fmt_date(start)} to {fmt_date(end)}"


def _days(n: int) -> str:
    return f"{n} working day" + ("" if n == 1 else "s")


# ---- general -----------------------------------------------------------------
def greeting(name: Optional[str]) -> str:
    who = f"Hi {name.split()[0]}! " if name else "Hello! "
    return (who + "I'm the Leave Assistant. I can check your leave balance, apply for leave, "
            "change the dates of a request, cancel a request, or list your requests. "
            "What would you like to do?")


def help_text() -> str:
    return ("I can help with:\n"
            "  - checking your leave balance (\"how many sick days do I have left?\")\n"
            "  - applying for annual, sick or casual leave (\"annual leave 14 to 16 Dec\")\n"
            "  - changing a request (\"make it Friday instead\")\n"
            "  - cancelling a request (\"cancel LR-1001\")\n"
            "  - listing your requests (\"show my leave requests\")\n"
            "Please start by telling me your employee ID (for example E1001).")


def out_of_scope() -> str:
    return ("Sorry, I can only help with leave: balances, applying, changing, cancelling and "
            "listing requests. Type \"help\" to see examples.")


def empty_input() -> str:
    return "I didn't catch that - could you type your request again?"


def thanks() -> str:
    return "You're welcome! Anything else I can help with?"


def bye() -> str:
    return "Goodbye! Have a good day."


def reset_done() -> str:
    return "Okay, I've dropped that. Nothing was changed. What would you like to do next?"


def draft_dropped() -> str:
    return "Okay, I've dropped that draft. Nothing was submitted or changed."


def nothing_to_confirm() -> str:
    return "There's nothing waiting for confirmation right now. What would you like to do?"


def ask_what_next() -> str:
    return "What would you like to do - check balance, apply for leave, change or cancel a request?"


def hello_employee(name: str, employee_id: str) -> str:
    return f"Thanks, {name} ({employee_id})."


def employee_not_found(employee_id: str) -> str:
    return (f"I couldn't find an employee with ID {employee_id}. "
            "Please check it and try again (format: E followed by 4 digits).")


def service_error(message: str, can_retry: bool) -> str:
    tail = (" Nothing was changed. Say \"yes\" to try again, or tell me what to change."
            if can_retry else " Nothing was changed. Please try again in a moment.")
    return f"I couldn't complete that: {message}{tail}"


# ---- asking for missing details ----------------------------------------------
def ask_employee() -> str:
    return "Could you share your employee ID first (for example E1001)?"


def ask_leave_type(balances: dict) -> str:
    opts = ", ".join(f"{label(t)} ({n} left)" for t, n in balances.items())
    return f"Which type of leave do you need? Options: {opts}."


def ask_start(length: Optional[int]) -> str:
    extra = f" ({_days(length)})" if length else ""
    return f"What's the first day of your leave{extra}? (for example 14 Dec, or \"next Monday\")"


def ask_end() -> str:
    return "And the last day of your leave? (or tell me how many days, like \"3 days\")"


def ask_new_dates(req: dict) -> str:
    return (f"{req['id']} is {label(req['leave_type'])} for "
            f"{fmt_range(req['start'], req['end'])}. What new dates would you like?")


def ask_change() -> str:
    return "No problem - what would you like to change (leave type, start date or end date)?"


def ask_yes_no() -> str:
    return "Please answer \"yes\" to confirm or \"no\" to change something."


def unsupported_type(name: str) -> str:
    return (f"I can't handle \"{name}\" leave yet. I support annual, sick and casual leave. "
            "Which of those would you like?")


def half_day_unsupported() -> str:
    return "Note: half-day leave isn't supported yet, so I'll work in full days."


def cannot_change_type() -> str:
    return ("I can't change the type of an existing request. If you need a different type, "
            "cancel it and apply again.")


def no_change() -> str:
    return "Those are the same dates as the current request, so nothing needs to change."


# ---- problems found by validation --------------------------------------------
def issue(i, others: Optional[dict] = None) -> str:
    d = i.data
    if i.code == "end_before_start":
        return (f"The end date ({fmt_date(d['end'])}) is before the start date "
                f"({fmt_date(d['start'])}). What should the last day be?")
    if i.code == "non_working_start":
        return (f"{fmt_date(d['date'])} is {d['reason']}, not a working day. "
                "Which working day should the leave start on?")
    if i.code == "non_working_end":
        return (f"{fmt_date(d['date'])} is {d['reason']}, not a working day. "
                "Which working day should the leave end on?")
    if i.code == "past_date":
        extra = (f" Sick leave can be recorded up to {d['backdate']} days back."
                 if d["backdate"] else "")
        return f"{fmt_date(d['date'])} has already passed.{extra} Please pick another start date."
    if i.code == "short_notice":
        return (f"{label(d['leave_type'])} needs at least {d['notice']} days' notice, so "
                f"{fmt_date(d['date'])} is too soon. Please pick a later start date.")
    if i.code == "too_long":
        return (f"That's {_days(d['days'])}, but {label(d['leave_type'])} allows at most "
                f"{d['max']} in a row. Please shorten it or tell me different dates.")
    if i.code == "overlap":
        r = i.data["request"]
        return (f"That clashes with your existing request {r['id']} ({label(r['leave_type'])}, "
                f"{fmt_range(r['start'], r['end'])}, {r['status'].lower()}). "
                "Please choose different dates.")
    if i.code == "insufficient_balance":
        alt = ""
        if others:
            alt = " Other balances: " + ", ".join(f"{label(t)} {n}" for t, n in others.items()) + "."
        return (f"You need {_days(d['needed'])} but only have {d['available']} of "
                f"{label(d['leave_type'])} available.{alt} "
                "You can shorten the leave, pick other dates, or switch the leave type.")
    return "Something about those details isn't valid. Could you adjust them?"


# ---- confirmation ------------------------------------------------------------
def confirm_summary(info: dict) -> str:
    """``info`` is built by the dialogue manager from validated state."""
    lines = []
    if info["mode"] == "update":
        o = info["original"]
        lines += [f"Here is the change to {o['id']}:",
                  f"  Current : {fmt_range(o['start'], o['end'])} ({_days(o['days'])})",
                  f"  New     : {fmt_range(info['start'], info['end'])} ({_days(info['days'])})"]
    else:
        lines += ["Please review your leave request:",
                  f"  Employee: {info['employee']}",
                  f"  Type    : {label(info['leave_type'])}",
                  f"  Dates   : {fmt_range(info['start'], info['end'])} ({_days(info['days'])})"]
        if info.get("reason"):
            lines.append(f"  Reason  : {info['reason']}")
    if info.get("skipped"):
        lines.append("  Not counted: " + ", ".join(info["skipped"]))
    lines.append(f"  Balance : {label(info['leave_type'])} {info['balance_before']} -> "
                 f"{info['balance_after']} days")
    lines.append("Shall I go ahead? (yes / no)")
    return "\n".join(lines)


def confirm_cancel(req: dict) -> str:
    return (f"You want to cancel {req['id']}: {label(req['leave_type'])}, "
            f"{fmt_range(req['start'], req['end'])} ({_days(req['days'])}, "
            f"{req['status'].lower()}). The {req['days']} day(s) will go back to your balance. "
            "Cancel it? (yes / no)")


def cancel_aborted() -> str:
    return "Okay, I've kept the request as it is. Nothing was cancelled."


# ---- results of real actions -------------------------------------------------
def submitted(req: dict, balance_left: int) -> str:
    return (f"Done! Your leave request {req['id']} has been submitted "
            f"({label(req['leave_type'])}, {fmt_range(req['start'], req['end'])}, "
            f"{_days(req['days'])}). Status: {req['status']} - it now goes to your manager for "
            f"approval. Remaining {label(req['leave_type']).lower()}: {balance_left} days.")


def updated(req: dict, balance_left: int) -> str:
    return (f"Done! {req['id']} now covers {fmt_range(req['start'], req['end'])} "
            f"({_days(req['days'])}). Status: {req['status']}. "
            f"Remaining {label(req['leave_type']).lower()}: {balance_left} days.")


def cancelled(req: dict, balance_left: int) -> str:
    return (f"Done! {req['id']} has been cancelled. Remaining "
            f"{label(req['leave_type']).lower()}: {balance_left} days.")


# ---- reports -----------------------------------------------------------------
def balance_report(name: str, balances: dict, leave_type: Optional[str]) -> str:
    if leave_type and leave_type in balances:
        return f"{name}, you have {balances[leave_type]} days of {label(leave_type).lower()} left."
    rows = "\n".join(f"  {label(t):<13}: {n} days" for t, n in balances.items())
    return f"Leave balance for {name}:\n{rows}"


def request_list(reqs: list[dict]) -> str:
    if not reqs:
        return "You have no leave requests on record."
    rows = "\n".join(f"  {r['id']}  {label(r['leave_type']):<13} {fmt_range(r['start'], r['end'])}"
                     f"  {_days(r['days'])}  [{r['status']}]" for r in reqs)
    return "Your leave requests:\n" + rows


def request_not_found(request_id: str) -> str:
    return (f"I couldn't find an active request {request_id} on your account. "
            "Say \"show my leave requests\" to see the valid IDs.")


def no_requests() -> str:
    return "You don't have any active leave requests to work with."


def ambiguous_requests(reqs: list[dict], action: str) -> str:
    rows = "\n".join(f"  {i}. {r['id']}  {label(r['leave_type'])}  "
                     f"{fmt_range(r['start'], r['end'])}  [{r['status']}]"
                     for i, r in enumerate(reqs, 1))
    return (f"You have more than one request. Which one do you want to {action}?\n{rows}\n"
            "Reply with the request ID or the number.")
