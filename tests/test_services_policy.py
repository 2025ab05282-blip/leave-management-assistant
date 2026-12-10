"""Member 3 - mock back-end and policy tests."""
import unittest
from datetime import date

from leave_assistant.policy import validate_leave
from leave_assistant.services import MockLeaveService, ServiceError

TODAY = date(2026, 12, 4)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.svc = MockLeaveService(today=TODAY)

    def test_lookup_and_unknown_employee(self):
        self.assertEqual(self.svc.get_employee("E1001")["name"], "Aarav Mehta")
        self.assertIsNone(self.svc.get_employee("E9999"))

    def test_available_does_not_credit_another_employees_request(self):
        self.assertEqual(self.svc.available("E1003", "annual", "LR-1001"), 1)

    def test_working_days_skip_weekend_and_holiday(self):
        days = self.svc.working_days(date(2026, 12, 24), date(2026, 12, 28))
        self.assertEqual(days, [date(2026, 12, 24), date(2026, 12, 28)])
        self.assertEqual(self.svc.add_working_days(date(2026, 12, 7), 3), date(2026, 12, 9))

    def test_submit_update_cancel_adjust_balance(self):
        req = self.svc.submit_leave("E1001", "annual", date(2026, 12, 16), date(2026, 12, 18))
        self.assertEqual((req["id"], req["days"]), ("LR-2001", 3))
        self.assertEqual(self.svc.get_balances("E1001")["annual"], 15)
        self.svc.update_leave("LR-2001", date(2026, 12, 16), date(2026, 12, 16))
        self.assertEqual(self.svc.get_balances("E1001")["annual"], 17)
        self.svc.cancel_leave("LR-2001")
        self.assertEqual(self.svc.get_balances("E1001")["annual"], 18)

    def test_update_rejects_dates_without_working_days_without_changes(self):
        request = self.svc.get_request("LR-1001")
        balance = self.svc.get_balances("E1001")
        with self.assertRaises(ServiceError):
            self.svc.update_leave("LR-1001", date(2026, 12, 19), date(2026, 12, 20))
        self.assertEqual(self.svc.get_request("LR-1001"), request)
        self.assertEqual(self.svc.get_balances("E1001"), balance)

    def test_update_can_reuse_days_already_held(self):
        req = self.svc.submit_leave("E1003", "annual", date(2026, 12, 7), date(2026, 12, 7))
        self.assertEqual(self.svc.get_balances("E1003")["annual"], 0)
        updated = self.svc.update_leave(req["id"], date(2026, 12, 8), date(2026, 12, 8))
        self.assertEqual(updated["start"], date(2026, 12, 8))
        self.assertEqual(self.svc.get_balances("E1003")["annual"], 0)

    def test_update_with_insufficient_balance_leaves_request_unchanged(self):
        req = self.svc.submit_leave("E1003", "annual", date(2026, 12, 7), date(2026, 12, 7))
        with self.assertRaises(ServiceError):
            self.svc.update_leave(req["id"], date(2026, 12, 7), date(2026, 12, 8))
        self.assertEqual(self.svc.get_request(req["id"]), req)
        self.assertEqual(self.svc.get_balances("E1003")["annual"], 0)

    def test_failure_injection_and_rejections(self):
        self.svc.inject_failures(1)
        with self.assertRaises(ServiceError):
            self.svc.get_balances("E1001")
        self.assertTrue(self.svc.get_balances("E1001"))
        with self.assertRaises(ServiceError):
            self.svc.cancel_leave("LR-9999")
        with self.assertRaises(ServiceError):
            self.svc.submit_leave("E1003", "annual", date(2026, 12, 7), date(2026, 12, 8))


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.svc = MockLeaveService(today=TODAY)

    def codes(self, t, s, e, emp="E1001", **kw):
        return [i.code for i in validate_leave(self.svc, emp, t, s, e, TODAY, **kw)]

    def test_valid(self):
        self.assertEqual(self.codes("annual", date(2026, 12, 16), date(2026, 12, 17)), [])

    def test_rules(self):
        self.assertIn("non_working_start", self.codes("sick", date(2026, 12, 5), None))
        self.assertIn("non_working_start", self.codes("annual", date(2026, 12, 25), None))
        self.assertIn("end_before_start", self.codes("annual", date(2026, 12, 17), date(2026, 12, 16)))
        self.assertIn("past_date", self.codes("annual", date(2026, 12, 3), None))
        self.assertEqual(self.codes("sick", date(2026, 12, 3), None), [])
        self.assertIn("short_notice", self.codes("annual", date(2026, 12, 4), None))
        self.assertIn("too_long", self.codes("casual", date(2026, 12, 7), date(2026, 12, 11)))
        self.assertIn("overlap", self.codes("annual", date(2026, 12, 15), date(2026, 12, 16)))
        self.assertIn("insufficient_balance", self.codes("annual", date(2026, 12, 7), date(2026, 12, 8), emp="E1003"))

    def test_update_ignores_own_request(self):
        self.assertEqual(self.codes("annual", date(2026, 12, 14), date(2026, 12, 15), exclude_request_id="LR-1001"), [])


if __name__ == "__main__":
    unittest.main()
