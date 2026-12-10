# Leave Management Assistant — Group 167

A task-oriented assistant for checking synthetic leave balances and submitting, updating, or cancelling mock leave requests. Changes require confirmation. Data and conversation state are kept in memory and reset when the program exits.

## Setup

Install Python 3.9 or later. The application uses only Python's standard library: no packages, credentials, environment variables, or `.env` file are required.

## Run

```sh
python3 main.py --today 2026-12-04
```

Use a sample employee ID from `E1001` to `E1004`. For example, enter `E1001`, then `annual leave 16 Dec to 18 Dec`, then `yes`. The fixed date makes the bundled calendar and examples reproducible. Enter `/quit` to exit.

Run the tests and replay the example scenarios:

```sh
python3 -m unittest discover -s tests -t .
python3 scripts/run_scenarios.py
```

The scenario script writes `docs/TRANSCRIPTS.md`. The optional local HTTP interface can be started with `python3 -m leave_assistant.api --port 8000 --today 2026-12-04`; send a JSON POST to `/chat` with `session_id` and `message`.

The language understanding is rule-based and supports a limited vocabulary and date formats. The mock service does not authenticate users or persist data. The sample holidays cover a limited date range.

## AI assistance

AI tools assisted with scaffolding and subsequent code and test changes. Team members should review, run, and explain their own contributions and disclose the assistance in the report.
