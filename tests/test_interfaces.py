"""Member 4 - responses, API and transcript-runner tests."""
import json
import threading
import unittest
import urllib.request
from datetime import date
from http.server import HTTPServer

from leave_assistant import responses as R
from leave_assistant.api import make_handler
from scripts import run_scenarios

TODAY = date(2026, 12, 4)


class ResponseTests(unittest.TestCase):
    def test_formatting(self):
        self.assertEqual(R.fmt_date(date(2026, 12, 4)), "Fri, 04 Dec 2026")
        self.assertEqual(R.fmt_range(date(2026, 12, 4), date(2026, 12, 4)), "Fri, 04 Dec 2026")

    def test_done_messages_use_returned_data(self):
        req = {"id": "LR-2001", "leave_type": "sick", "start": date(2026, 12, 8),
               "end": date(2026, 12, 8), "days": 1, "status": "PENDING"}
        msg = R.submitted(req, 9)
        self.assertIn("LR-2001", msg)
        self.assertIn("9 days", msg)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), make_handler(TODAY))
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, payload: bytes):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/chat", data=payload, method="POST")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_chat_keeps_session_state(self):
        self.post(json.dumps({"session_id": "a", "message": "E1001"}).encode())
        code, body = self.post(json.dumps({"session_id": "a", "message": "show my balances"}).encode())
        self.assertEqual(code, 200)
        self.assertIn("Annual leave", body["reply"])
        code, body = self.post(json.dumps({"session_id": "b", "message": "show my balances"}).encode())
        self.assertIn("employee ID", body["reply"])       # separate session

    def test_bad_request(self):
        code, _ = self.post(b"not json")
        self.assertEqual(code, 400)


class TranscriptTests(unittest.TestCase):
    def test_scenarios_run_end_to_end(self):
        text = run_scenarios.run_all(print_out=False)
        for needle in ("LR-2001 has been submitted", "has been cancelled",
                       "temporarily unavailable", "only help with leave"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
