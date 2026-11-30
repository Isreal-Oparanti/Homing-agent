# ADR 0001: One Python process, SQLite, no web app

**Status:** accepted · 28 Nov 2026

## Context
We have about 70 hours, solo. Judges must clone the repo and get it running in under 15 minutes from the README. The student's interface can be Telegram, which they already use. Homing Python used Next.js, FastAPI, a worker and Postgres. That was right for a product with screens, and too much for this one.

## Decision
- Python 3.13 or newer, managed with `uv`. (It said 3.11 until 30 Nov, when CI showed the tests fail on 3.11: everything is built and tested on 3.13.)
- One process, `homing run`, using asyncio tasks for the sources, the pipeline, the scheduler and the control.
- Standard-library `sqlite3` for state, with files on disk for the library and `calendar.ics`.
- `httpx` for the model and Telegram. No web framework and no bot framework.
- No web app. Telegram is the interface, and `homing watch` is the live view.

## Consequences
- Setup is `uv sync`, copying `.env`, then `homing replay` or `homing run`. There's no database server and no Docker.
- One student per install. Multi-user would need a server, which is after the hackathon.
- Cancelling asyncio tasks gives us a kill switch that cancels in-flight calls.
