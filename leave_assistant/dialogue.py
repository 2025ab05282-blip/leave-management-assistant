"""Dialogue manager (Member 2).

``LeaveAssistant.respond(text)`` is the single entry point:

    text -> nlu.parse -> route by intent + state -> merge slots -> validate
         -> ask for what's missing | show summary | commit via service -> reply

Key behaviours
* slot filling from free text, several details per message
* every turn re-validates the *whole* draft (policy.validate_leave), so a
  correction automatically re-checks everything that depended on it
* nothing is written before an explicit "yes"; results reported come from the
  real service return value
* clarifying questions (employee ID, which request) park the original input in
  ``state.pending_ext`` and resume it once answered
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from . import policy, responses as R
from .nlu import Extraction, parse
from .services import MockLeaveService, ServiceError
from .state import DialogueState

SIDE_INTENTS = {"greet", "help", "thanks", "bye", "balance", "list", "offtopic"}


class LeaveAssistant:
    def __init__(self, service: Optional[MockLeaveService] = None, today: Optional[date] = None):
        self.today = today or date.today()
        self.svc = service or MockLeaveService(today=self.today)
        self.state = DialogueState()

    # ------------------------------------------------------------------ API
    def respond(self, text: str) -> str:
        st = self.state
        st.history.append(("user", text))
        try:
            reply = self._handle(parse(text, self.today))
        except ServiceError as exc:
            reply = R.service_error(str(exc), can_retry=st.stage == "confirming")
        st.history.append(("assistant", reply))
        return reply

    # ------------------------------------------------------------- top level
    def _handle(self, ext: Extraction) -> str:
        st, svc = self.state, self.svc
        if not ext.raw.strip():
            return R.empty_input()
        if ext.intent == "reset":
            st.reset_draft()
            return R.reset_done()

        notes: list[str] = []
        if ext.employee_id and ext.employee_id != st.employee_id:
            emp = svc.get_employee(ext.employee_id)
            if emp is None:
                return R.employee_not_found(ext.employee_id)
            if st.employee_id is not None:          # a different person: start clean
                st.reset_draft()
                st.last_request_id = None
            st.employee_id, st.employee_name = emp["id"], emp["name"]
            notes.append(R.hello_employee(emp["name"], emp["id"]))

        # resume input that was parked while we asked for the employee ID
        if st.pending_ext is not None and st.employee_id and not st.candidates:
            pend, st.pending_ext = st.pending_ext, None
            if ext.intent is None:
                ext = pend

        reply = self._route(ext)
        return "\n\n".join(notes + [reply])

    def _route(self, ext: Extraction) -> str:
        st = self.state
        intent = ext.intent

        # answer to "which request?"
        if st.expecting == "request_id" and st.candidates:
            picked = self._pick_candidate(ext)
            if picked:
                pend, st.pending_ext = st.pending_ext, None
                mode, st.candidates = st.mode, []
                return self._begin_target(mode, picked, pend or ext)
            if intent is None:
                return R.ambiguous_requests(self._candidate_requests(), st.mode)
            st.reset_draft()      # user moved on to something else

        if st.stage == "confirming":
            early = self._confirm_stage(ext)
            if early is not None:
                return early

        if ext.unsupported_type and intent in (None, "apply", "update"):
            st.mode = st.mode or "apply"
            st.stage = "collecting" if st.mode == "apply" else st.stage
            return R.unsupported_type(ext.unsupported_type)

        if intent in SIDE_INTENTS:
            return self._side(intent, ext)

        if intent == "cancel":
            if st.mode in ("apply", "update") and not ext.request_id:
                st.reset_draft()
                return R.draft_dropped()
            return self._start_cancel(ext)
        if intent == "update":
            if st.mode == "apply" or (st.mode == "update" and st.target_request_id):
                return self._collect(ext)      # a correction of the draft in progress
            return self._start_update(ext)
        if intent == "apply":
            if st.mode != "apply":
                st.reset_draft()
                st.mode = "apply"
            return self._collect(ext)

        # no intent of its own: continue whatever is in progress
        if st.mode in ("apply", "update") and (st.mode == "apply" or st.target_request_id):
            return self._collect(ext)
        if ext.affirm or ext.deny:
            return R.nothing_to_confirm()
        if ext.employee_id:
            return R.ask_what_next()
        return R.out_of_scope()

    # -------------------------------------------------------- confirm stage
    def _confirm_stage(self, ext: Extraction) -> Optional[str]:
        """Handle a reply while a summary is waiting. None = treat as a correction."""
        st = self.state
        if st.mode == "cancel":
            if ext.affirm:
                return self._commit()
            if ext.deny or ext.intent in ("cancel", "reset"):
                st.reset_draft()
                return R.cancel_aborted()
            return R.ask_yes_no()
        info = ext.has_leave_info
        if ext.affirm and not info:
            return self._commit()
        if ext.intent == "cancel":
            st.reset_draft()
            return R.draft_dropped()
        if info or ext.intent in ("apply", "update") or ext.intent in SIDE_INTENTS:
            return None
        if ext.deny:
            st.stage, st.expecting = "collecting", "change"
            return R.ask_change()
        return R.ask_yes_no()

    # ----------------------------------------------------------- side intents
    def _side(self, intent: str, ext: Extraction) -> str:
        st, svc = self.state, self.svc
        if intent == "greet":
            reply = R.greeting(st.employee_name)
        elif intent == "help":
            reply = R.help_text()
        elif intent == "thanks":
            reply = R.thanks()
        elif intent == "bye":
            reply = R.bye()
        elif intent == "offtopic":
            reply = R.out_of_scope()
        else:  # balance / list need an employee
            if st.employee_id is None:
                st.pending_ext = ext
                st.expecting = "employee_id"
                return R.ask_employee()
            if intent == "balance":
                reply = R.balance_report(st.employee_name, svc.get_balances(st.employee_id),
                                         ext.leave_type)
            else:
                reply = R.request_list(svc.list_requests(st.employee_id))
        if intent not in ("bye", "thanks") and self._draft_active():
            reply += "\n\nBack to your request:\n" + self._advance()
        return reply

    def _draft_active(self) -> bool:
        st = self.state
        return st.mode == "apply" or (st.mode in ("update", "cancel") and bool(st.target_request_id))

    # ------------------------------------------------------ target selection
    def _candidate_requests(self) -> list[dict]:
        return [r for r in self.svc.list_requests(self.state.employee_id)
                if r["id"] in self.state.candidates]

    def _pick_candidate(self, ext: Extraction) -> Optional[str]:
        st = self.state
        if ext.request_id in st.candidates:
            return ext.request_id
        if ext.choice and 1 <= ext.choice <= len(st.candidates):
            return st.candidates[ext.choice - 1]
        return None

    def _resolve_target(self, ext: Extraction, mode: str) -> tuple[Optional[str], Optional[str]]:
        """Work out which existing request the user means -> (request_id, reply)."""
        st, svc = self.state, self.svc
        if ext.request_id:
            r = svc.get_request(ext.request_id, st.employee_id)
            if r is None or r["status"] == "CANCELLED":
                return None, R.request_not_found(ext.request_id)
            return r["id"], None
        live = [r for r in svc.list_requests(st.employee_id) if r["end"] >= self.today]
        if mode == "cancel" and ext.dates:
            hit = [r for r in live if any(r["start"] <= m.value <= r["end"] for m in ext.dates)]
            if len(hit) == 1:
                return hit[0]["id"], None
        if st.last_request_id:
            last = svc.get_request(st.last_request_id, st.employee_id)
            if last and last["status"] != "CANCELLED":
                return last["id"], None
        if not live:
            return None, R.no_requests()
        if len(live) == 1:
            return live[0]["id"], None
        st.mode, st.expecting = mode, "request_id"
        st.candidates = [r["id"] for r in live]
        st.pending_ext = ext
        return None, R.ambiguous_requests(live, mode)

    def _need_employee(self, ext: Extraction) -> str:
        self.state.pending_ext = ext
        self.state.expecting = "employee_id"
        return R.ask_employee()

    def _begin_target(self, mode: str, rid: str, ext: Extraction) -> str:
        return self._begin_update(rid, ext) if mode == "update" else self._begin_cancel(rid)

    # ---------------------------------------------------------------- cancel
    def _start_cancel(self, ext: Extraction) -> str:
        if self.state.employee_id is None:
            return self._need_employee(ext)
        rid, reply = self._resolve_target(ext, "cancel")
        return reply if reply else self._begin_cancel(rid)

    def _begin_cancel(self, rid: str) -> str:
        st = self.state
        req = self.svc.get_request(rid, st.employee_id)
        st.reset_draft()
        st.mode, st.stage, st.expecting = "cancel", "confirming", "confirm"
        st.target_request_id = rid
        return R.confirm_cancel(req)

    # ---------------------------------------------------------------- update
    def _start_update(self, ext: Extraction) -> str:
        if self.state.employee_id is None:
            return self._need_employee(ext)
        rid, reply = self._resolve_target(ext, "update")
        return reply if reply else self._begin_update(rid, ext)

    def _begin_update(self, rid: str, ext: Extraction) -> str:
        st = self.state
        req = self.svc.get_request(rid, st.employee_id)
        st.reset_draft()
        st.mode, st.stage = "update", "collecting"
        st.target_request_id, st.original = rid, req
        st.leave_type, st.start_date, st.end_date = req["leave_type"], req["start"], req["end"]
        st.length = req["days"]
        st.reason = req.get("reason")
        return self._collect(ext)

    # ------------------------------------------------------- slot collection
    def _collect(self, ext: Extraction) -> str:
        st = self.state
        st.stage = "collecting"
        notes: list[str] = []

        if ext.leave_type:
            if st.mode == "update" and ext.leave_type != st.leave_type:
                notes.append(R.cannot_change_type())
            else:
                st.leave_type = ext.leave_type
        if ext.reason:
            st.reason = ext.reason
        if ext.half_day:
            notes.append(R.half_day_unsupported())

        dates_changed = self._merge_dates(ext)

        if st.mode == "update":
            o = st.original
            same = st.start_date == o["start"] and st.end_date == o["end"]
            if not dates_changed and not ext.has_leave_info:
                st.expecting = "new_dates"
                return "\n".join(notes + [R.ask_new_dates(o)])
            if same:
                st.stage, st.expecting = "idle", None
                st.reset_draft()
                return "\n".join(notes + [R.no_change()])
        return "\n".join(notes + [self._advance()])

    def _merge_dates(self, ext: Extraction) -> bool:
        """Apply dates / duration from ``ext`` to the draft. Returns True if any applied."""
        st, svc = self.state, self.svc
        ms = ext.dates
        explicit_end = False
        old_len = st.length
        touched = bool(ms) or ext.duration is not None or ext.extend

        if len(ms) >= 2:
            start = next((m for m in ms if m.role == "start"), ms[0])
            end = next((m for m in ms if m.role == "end"), ms[-1])
            if end is start:
                end = ms[1] if ms[0] is start else ms[0]
            st.start_date, st.end_date, explicit_end = start.value, end.value, True
        elif len(ms) == 1:
            m = ms[0]
            if m.role == "end":
                st.end_date, explicit_end = m.value, True
            elif m.role == "start" or st.expecting == "start_date":
                st.start_date = m.value
                if st.end_date is None or st.expecting == "start_date":
                    st.end_date = None      # recomputed below from length / single day
                    if m.role != "start" and ext.duration is None and not st.length:
                        st.end_date = m.value
            elif st.start_date and st.end_date:         # "make it Friday": shift, keep length
                st.start_date = m.value
                st.end_date = None
                st.length = old_len
            elif st.start_date:
                st.end_date, explicit_end = m.value, True
            else:                                        # first date, no cue: single day
                st.start_date = m.value
                st.end_date = m.value if not st.length and ext.duration is None else None

        if ext.extend and ext.duration and not len(ms) and st.end_date:
            st.length = (st.length or 1) + ext.duration
            st.end_date = None
        elif ext.duration is not None and not explicit_end:
            st.length = ext.duration
            st.end_date = None

        if st.start_date and st.end_date is None and st.length and st.expecting != "end_date":
            st.end_date = svc.add_working_days(st.start_date, st.length)
        if st.start_date and st.end_date and st.end_date >= st.start_date:
            st.length = len(svc.working_days(st.start_date, st.end_date))
        return touched

    # ------------------------------------------- validate / ask / summarise
    def _advance(self) -> str:
        """Decide the next move: ask, report a problem, or show the summary."""
        st, svc = self.state, self.svc
        if st.employee_id is None:
            st.expecting = "employee_id"
            return R.ask_employee()
        if st.leave_type is None:
            st.expecting = "leave_type"
            return R.ask_leave_type(svc.get_balances(st.employee_id))
        if st.start_date is None:
            st.expecting = "start_date"
            return R.ask_start(st.length)

        issues = policy.validate_leave(svc, st.employee_id, st.leave_type, st.start_date,
                                       st.end_date, self.today, st.target_request_id)
        if issues:
            return self._report_issue(issues[0])
        if st.end_date is None:
            st.expecting = "end_date"
            return R.ask_end()

        st.stage, st.expecting = "confirming", "confirm"
        return R.confirm_summary(self._summary_info())

    def _report_issue(self, issue: policy.Issue) -> str:
        st = self.state
        others = None
        if issue.field == "start_date":
            st.start_date = st.end_date = None      # length kept: a new start re-derives the end
            st.expecting = "start_date"
        elif issue.field == "end_date":
            st.end_date, st.length = None, None
            st.expecting = "end_date"
        else:
            st.expecting = "fix"
            if issue.code == "insufficient_balance":
                bal = self.svc.get_balances(st.employee_id)
                others = {t: n for t, n in bal.items() if t != st.leave_type}
        return R.issue(issue, others)

    def _summary_info(self) -> dict:
        st, svc = self.state, self.svc
        days = svc.working_days(st.start_date, st.end_date)
        skipped = []
        weekend = sum(1 for k in range((st.end_date - st.start_date).days + 1)
                      if (d := st.start_date.fromordinal(st.start_date.toordinal() + k)).weekday() >= 5)
        if weekend:
            skipped.append(f"{weekend} weekend day(s)")
        d = st.start_date
        while d <= st.end_date:
            if svc.holiday_name(d):
                skipped.append(f"{svc.holiday_name(d)} ({R.fmt_date(d)})")
            d = d.fromordinal(d.toordinal() + 1)
        before = svc.available(st.employee_id, st.leave_type, st.target_request_id)
        return {"mode": st.mode, "employee": f"{st.employee_name} ({st.employee_id})",
                "leave_type": st.leave_type, "start": st.start_date, "end": st.end_date,
                "days": len(days), "reason": st.reason, "skipped": skipped,
                "balance_before": before, "balance_after": before - len(days),
                "original": st.original}

    # ----------------------------------------------------------------- commit
    def _commit(self) -> str:
        """Perform the confirmed action. State is only cleared on real success."""
        st, svc = self.state, self.svc
        if st.mode == "apply":
            req = svc.submit_leave(st.employee_id, st.leave_type, st.start_date,
                                   st.end_date, st.reason)
            left = svc.get_balances(st.employee_id)[req["leave_type"]]
            reply = R.submitted(req, left)
        elif st.mode == "update":
            req = svc.update_leave(st.target_request_id, st.start_date, st.end_date)
            left = svc.get_balances(st.employee_id)[req["leave_type"]]
            reply = R.updated(req, left)
        else:
            req = svc.cancel_leave(st.target_request_id)
            left = svc.get_balances(st.employee_id)[req["leave_type"]]
            reply = R.cancelled(req, left)
        if st.mode != "cancel":
            st.last_request_id = req["id"]
        else:
            st.last_request_id = None if st.last_request_id == req["id"] else st.last_request_id
        st.reset_draft()
        return reply
