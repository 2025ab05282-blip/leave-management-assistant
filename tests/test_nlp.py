"""NLP and date parsing tests."""
import unittest
from datetime import date

from leave_assistant.dateparse import find_dates
from leave_assistant.nlp import parse

TODAY = date(2026, 12, 4)  # a Friday


class DateParsingTests(unittest.TestCase):
    def test_formats(self):
        cases = {
            "on 2026-12-14": date(2026, 12, 14),
            "on 14/12/2026": date(2026, 12, 14),
            "on 14th Dec": date(2026, 12, 14),
            "december 14, 2026": date(2026, 12, 14),
            "tomorrow": date(2026, 12, 5),
            "day after tomorrow": date(2026, 12, 6),
            "monday": date(2026, 12, 7),
            "next monday": date(2026, 12, 7),
            "next friday": date(2026, 12, 11),
            "friday": date(2026, 12, 11),     # today is Friday -> the coming one
            "jan 5": date(2027, 1, 5),        # rolls into next year
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(find_dates(text, TODAY)[0].value, want)

    def test_range_and_roles(self):
        ms = find_dates("from 16 dec to 18 dec", TODAY)
        self.assertEqual([(m.value, m.role) for m in ms],
                         [(date(2026, 12, 16), "start"), (date(2026, 12, 18), "end")])
        ms = find_dates("10-12 dec", TODAY)
        self.assertEqual([m.value.day for m in ms], [10, 12])

    def test_change_to_is_not_an_end_date(self):
        self.assertIsNone(find_dates("change it to friday", TODAY)[0].role)
        self.assertEqual(find_dates("extend till friday", TODAY)[0].role, "end")

    def test_invalid_date_ignored(self):
        self.assertEqual(find_dates("on 31 feb", TODAY), [])


class NlpTests(unittest.TestCase):
    def test_multiple_slots_in_one_message(self):
        ex = parse("I'm E1001, need annual leave from 16 Dec to 18 Dec because of a family function", TODAY)
        self.assertEqual((ex.intent, ex.employee_id, ex.leave_type), ("apply", "E1001", "annual"))
        self.assertEqual(len(ex.dates), 2)
        self.assertEqual(ex.reason, "a family function")

    def test_intents(self):
        for text, want in {
            "how many sick days do I have left?": "balance",
            "cancel LR-1001": "cancel",
            "make it Friday instead": "update",
            "show my leave requests": "list",
            "hello": "greet",
            "what's the weather today": "offtopic",
        }.items():
            with self.subTest(text=text):
                self.assertEqual(parse(text, TODAY).intent, want)

    def test_duration_not_taken_from_a_date(self):
        self.assertIsNone(parse("leave on 10 dec", TODAY).duration)
        self.assertEqual(parse("three days from monday", TODAY).duration, 3)

    def test_confirmations(self):
        self.assertTrue(parse("yes please", TODAY).affirm)
        self.assertTrue(parse("No, make it 8 Dec", TODAY).deny)

    def test_unsupported_type_and_empty(self):
        self.assertEqual(parse("maternity leave", TODAY).unsupported_type, "maternity")
        self.assertIsNone(parse("   ", TODAY).intent)


if __name__ == "__main__":
    unittest.main()
