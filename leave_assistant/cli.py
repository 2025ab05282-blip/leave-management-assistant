"""Command-line chat interface (Member 4).

    python -m leave_assistant.cli --today 2026-12-04

Debug commands: /state  /fail [n]  /reset  /quit
"""
from __future__ import annotations

import argparse
import json
from datetime import date

from .dialogue import LeaveAssistant

BANNER = ("Leave Assistant (Group 167) - type 'help' for examples, '/quit' to exit.\n"
          "Demo employees: E1001, E1002, E1003, E1004 (synthetic data).")


def run(today: date) -> None:
    bot = LeaveAssistant(today=today)
    print(BANNER)
    print(f"[reference date: {today.isoformat()}]\n")
    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text in ("/quit", "/exit"):
            break
        if text == "/state":
            print(json.dumps(bot.state.snapshot(), indent=2))
            continue
        if text.startswith("/fail"):
            parts = text.split()
            n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
            bot.svc.inject_failures(n)
            print(f"[next {n} back-end call(s) will fail]")
            continue
        if text == "/reset":
            bot = LeaveAssistant(today=today)
            print("[conversation reset]")
            continue
        print(f"Bot: {bot.respond(text)}\n")


def main() -> None:
    p = argparse.ArgumentParser(description="Leave management assistant (CLI)")
    p.add_argument("--today", type=date.fromisoformat, default=date.today(),
                   help="reference date YYYY-MM-DD (use 2026-12-04 to reproduce the report)")
    run(p.parse_args().today)


if __name__ == "__main__":
    main()
