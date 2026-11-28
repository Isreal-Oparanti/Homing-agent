# 02 · Data model

Everything lives in one SQLite file, `.homing/homing.db` (set by `HOMING_HOME`). The library files and `calendar.ics` sit beside it, and real traces go in `.homing/traces/`. Deleting `.homing/` is a full reset.

Times are stored in UTC as ISO 8601 text. The original words are always kept beside a parsed date (`due_text` next to `due_at`), so a date can be worked out again if the time zone or the parser changes.

## Records in code

`src/homing/records.py` (**built**):

| Record | Fields |
|---|---|
| `Message` | `id` (stable hash), `source`, `channel`, `sender`, `sent_at`, `text`, `attachments`, `is_system`, `is_deleted`, `is_edited` |
| `Attachment` | `filename`, `kind` (`document` · `image` · `audio` · `video` · `sticker` · `other`), `included`, `location`, `display_name` |

## Tables

| Table | Key columns | Notes |
|---|---|---|
| `messages` | `id` PK, `source`, `channel`, `sender`, `sent_at`, `text`, `attachments` (JSON), `flags` (JSON), `seen_at` | Insert-or-ignore on `id`, so a replay never duplicates. |
| `sortings` | `message_id` PK, `kind`, `course`, `quote`, `fields` (JSON), `model`, `verified`, `dropped_reason` | One row per message. A dropped sorting stays, with its reason. |
| `profile` | `key` PK, `value` (JSON), `sure` (bool), `asked_at`, `answered_at` | Courses, official channel, rep, timetable, time zone. |
| `materials` | `id`, `course`, `sha256`, `display_name`, `path`, `first_message_id`, `replaces_id`, `times_posted` | Unique on `sha256`. A repeat post adds to `times_posted`. |
| `deadlines` | `id`, `course`, `item`, `status`, `planning_due_at`, `settled_due_at`, `updated_at` | Never deleted. `cancelled` is a status, set only by the evidence rules. |
| `claims` | `id`, `deadline_id`, `message_id`, `due_text`, `due_at`, `basis`, `direction`, `quote`, `weight` | Every claim stays, so the evidence can be shown and replayed. |
| `details` | `id`, `course`, `message_id`, `quote`, `summary` | Useful facts, with who said them. |
| `deliveries` | `id`, `kind` (`alert` or a brief kind), `sent_at`, `text`, `telegram_message_id`, `run_id` | Everything sent to the student. |
| `model_calls` | `id`, `run_id`, `purpose`, `model`, `prompt_tokens`, `completion_tokens`, `reasoning_tokens`, `ms`, `cache_hit`, `cache_key` | Cost and speed, per call. |
| `model_cache` | `cache_key` PK, `response` (JSON) | Same prompt, same answer, no new call. Mock mode reads only from here. |
| `runs` | `id`, `started_at`, `ended_at`, `status`, `trace_path` | |

## Trace events

Each line of `traces/<run-id>.jsonl` is one event (`audit/trace.py`, **built**):

```json
{"t": "2026-12-01T10:02:11Z", "wall": "2026-11-28T10:02:11Z", "run": "r_20261128T100200Z_a430",
 "seq": 41, "type": "decision", "summary": "CSC 505 assignment disputed: Thu vs Fri",
 "detail": {"message_id": "9f2c…", "claims": [12, 15], "planning_due_at": "2026-12-04T22:59:00Z"}}
```

`t` is the agent's clock, which is simulated in a replay. `wall` is the real time the line was written.

| `type` | Written when |
|---|---|
| `run_started` · `run_stopped` · `run_finished` | The run starts or ends, with the reason. |
| `message_seen` | A message enters the pipeline. |
| `screen_flag` | A message looks like it's addressing the agent. |
| `model_call` | A model request returns, with tokens and timing. |
| `sorting` | A sorting is accepted or dropped, with the reason. |
| `decision` | A deadline's status changes, with the claims behind it. |
| `tool_call` · `tool_result` | A tool is asked to act, and what happened. |
| `guard_blocked` | A tool refused an action (wrong recipient, path outside the library, a delete). |
| `delivery` | An alert or brief is sent. |

Real traces hold classmates' words, so they stay in `.homing/traces/`. Only traces from the made-up class are copied to the committed `traces/` folder.
