"""Member 2 - dialogue manager scenario tests (expected vs actual)."""
import unittest
from datetime import date

from leave_assistant.dialogue import LeaveAssistant

TODAY = date(2026, 12, 4)


def bot():
    return LeaveAssistant(today=TODAY)


def say(b, *msgs):
    out = None
    for m in msgs:
        out = b.respond(m)
    return out


class ScenarioTests(unittest.TestCase):
    def test_s1_balance_lookup(self):
        b = bot()
        r = say(b, "E1001", "how many sick days do I have left?")
        self.assertIn("8 days of sick leave", r)

    def test_s2_one_message_apply_and_confirm(self):
        b = bot()
        r = say(b, "I'm E1001, annual leave from 16 Dec to 18 Dec")
        self.assertIn("3 working days", r)
        self.assertEqual(b.svc.get_balances("E1001")["annual"], 18)   # nothing written yet
        r = say(b, "yes")
        self.assertIn("LR-2001", r)
        self.assertEqual(b.svc.get_balances("E1001")["annual"], 15)

    def test_s3_multi_turn_missing_slots(self):
        b = bot()
        self.assertIn("employee ID", say(b, "I want to take leave"))
        self.assertIn("type of leave", say(b, "E1002"))
        self.assertIn("first day", say(b, "casual"))
        self.assertIn("review", say(b, "next monday"))
        self.assertEqual(b.state.stage, "confirming")

    def test_s4_correction_before_submit(self):
        b = bot()
        say(b, "E1004 sick leave on 8 Dec")
        r = say(b, "no, make it 9 Dec instead")
        self.assertIn("Wed, 09 Dec 2026", r)
        self.assertNotIn("08 Dec", r)

    def test_s5_correction_after_submit_updates_request(self):
        b = bot()
        say(b, "E1004 sick leave on 8 Dec", "yes")
        r = say(b, "change it to Friday")
        self.assertIn("Current : Tue, 08 Dec 2026", r)
        self.assertIn("New     : Fri, 11 Dec 2026", r)
        r = say(b, "yes")
        self.assertIn("LR-2001 now covers Fri, 11 Dec 2026", r)

    def test_s6_correction_rechecks_dependents(self):
        """Changing the type must re-run the balance check on the same dates."""
        b = bot()
        r = say(b, "E1003 annual leave 10 Dec to 11 Dec")
        self.assertIn("only have 1", r)
        self.assertIn("review", say(b, "switch to sick leave"))

    def test_s7_ambiguous_cancel(self):
        b = bot()
        r = say(b, "E1001", "cancel my leave")
        self.assertIn("more than one", r)
        self.assertIn("Cancel it?", say(b, "LR-1002"))
        self.assertIn("has been cancelled", say(b, "yes"))
        self.assertEqual(b.svc.get_balances("E1001")["casual"], 6)

    def test_s8_service_error_then_retry(self):
        b = bot()
        say(b, "E1004 casual leave on 9 Dec")
        b.svc.inject_failures(1)
        r = say(b, "yes")
        self.assertIn("Nothing was changed", r)
        self.assertEqual(b.svc.get_balances("E1004")["casual"], 6)
        self.assertIn("LR-2001", say(b, "yes"))


class NegativeAndEdgeTests(unittest.TestCase):
    def test_n1_unknown_employee(self):
        r = say(bot(), "E9999 balance")
        self.assertIn("couldn't find an employee", r)

    def test_n2_out_of_scope_does_not_change_draft(self):
        b = bot()
        say(b, "E1004 casual leave on 9 Dec")
        before = b.state.snapshot()
        r = say(b, "what's the weather tomorrow?")
        self.assertIn("only help with leave", r)
        self.assertEqual(b.state.snapshot(), before)

    def test_n3_weekend_and_holiday_rejected(self):
        b = bot()
        say(b, "E1001 annual leave")
        self.assertIn("weekend", say(b, "Saturday"))
        self.assertIn("Christmas", say(b, "25 Dec"))

    def test_n4_overlap_rejected(self):
        r = say(bot(), "E1001 annual leave 14 Dec")
        self.assertIn("LR-1001", r)

    def test_n5_unsupported_type(self):
        self.assertIn("support annual, sick and casual", say(bot(), "E1001 I want maternity leave"))

    def test_n6_garbage_and_empty_input(self):
        b = bot()
        self.assertIn("didn't catch", say(b, "   "))
        self.assertIn("only help with leave", say(b, "asdf qwerty"))

    def test_n7_yes_without_pending_action(self):
        self.assertIn("nothing waiting", say(bot(), "yes"))

    def test_n8_other_employees_request_not_accessible(self):
        r = say(bot(), "E1001", "cancel LR-1003")        # belongs to E1002
        self.assertIn("couldn't find", r)

    def test_n9_never_claims_success_on_failure(self):
        b = bot()
        say(b, "E1004 casual leave on 9 Dec")
        b.svc.inject_failures(1)
        self.assertNotIn("Done!", say(b, "yes"))

    def test_n10_no_submit_without_confirmation(self):
        b = bot()
        say(b, "E1004 casual leave on 9 Dec", "no")
        self.assertEqual(b.svc.list_requests("E1004"), [])


if __name__ == "__main__":
    unittest.main()
