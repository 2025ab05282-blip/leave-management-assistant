"""Tiny JSON-over-HTTP API (Member 4), standard library only.

    python -m leave_assistant.api --port 8000 --today 2026-12-04
    curl -s localhost:8000/chat -d '{"session_id":"s1","message":"balance for E1001"}'

POST /chat   {"session_id": str, "message": str} -> {"reply": str, "state": {...}}
GET  /health -> {"status": "ok"}
One LeaveAssistant (and one mock back-end) is kept per session_id.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

from .dialogue import LeaveAssistant


def make_handler(today: date):
    sessions: dict[str, LeaveAssistant] = {}

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"status": "ok"})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/chat":
                return self._send(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length) or b"{}")
                message, sid = body["message"], str(body.get("session_id", "default"))
                if not isinstance(message, str):
                    raise TypeError
            except (ValueError, KeyError, TypeError):
                return self._send(400, {"error": "expected JSON {\"session_id\", \"message\"}"})
            bot = sessions.setdefault(sid, LeaveAssistant(today=today))
            self._send(200, {"reply": bot.respond(message), "state": bot.state.snapshot()})

        def log_message(self, *args):  # keep the console quiet
            pass

    return Handler


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--today", type=date.fromisoformat, default=date.today())
    a = p.parse_args()
    print(f"Serving on http://127.0.0.1:{a.port}  (reference date {a.today})")
    HTTPServer(("127.0.0.1", a.port), make_handler(a.today)).serve_forever()


if __name__ == "__main__":
    main()
