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
| `profile` | `key` PK, `value` (JSON), `sure` (bool), `asked_at`, `answered_at` | Keys: `courses`, `courses_maybe`, `official_channels`, `reps`, `reps_suggested` (from `--people`, never used until confirmed), `trusted` (set only by the student), `timetable`, `setup_finished`, `setup_finished_at`, `telegram_offset`, `briefs_sent`. `reps` holds display names as each source shows them: a rep on Telegram needs their Telegram name added with `homing setup --set reps=…`. |
| `materials` | `id`, `course`, `sha256`, `display_name`, `path`, `first_message_id`, `replaces_id`, `times_posted`, `added_at`, `read_status`, `read_reason`, `page_unit`, `page_count`, `text_sha`, `read_flags` (JSON), `flagged_pages` (JSON), `changes` (JSON) | Unique on `sha256`. A repeat post adds to `times_posted`. `added_at` is the agent's clock, so a replayed file arrives at its replayed time (migration 2). `read_status` is `read`, `no_text`, `not_read`, `unreadable` or `refused`, with `read_reason` in plain words. `text_sha` is the hash of the file's words, so a re-saved copy is a repeat. `changes` says which pages a new version added, changed or took out (migration 4). |
| `pages` | `material_id` + `number` PK, `text` | A file's text, page by page: PDF pages, slides, Word pages, or parts of plain text (`materials.page_unit`). |
| `notes` | `material_id` PK, `model`, `notes` (JSON: `kind`, `topics`, `key_terms`, `stressed`, `left_out`), `dropped` (JSON), `pages_read` (JSON), `written_at` | Only what passed the checks in `reading/notes.py`. `dropped` keeps every proposal thrown away, with why. |
| `cases` | `id`, `deadline_id` (unique), `status`, `goal`, `plan` (JSON), `notebook` (JSON), `kit_path`, `reason`, `runs`, `tokens`, `opened_at`, `updated_at` | One per test, exam or assignment. `status` is `open`, `working`, `ready`, `blocked`, `failed`, `stopped`, `stale` (its deadline changed, or the last run was cut off, so it runs again) or `closed` (its deadline was cancelled or has passed: no more runs). Each notebook note has a `kind`, `text`, the checked `quote`, its `source` (a message id, or a file id and pages) and a `label` saying who or which file. |
| `case_steps` | `case_id`, `run`, `n`, `thought`, `tool`, `args` (JSON), `ok`, `result`, `at` | Every step the planner took, why, and what the tool said back (as the model saw it, masked). A refused step has `ok` 0. |
| `page_index` · `message_index` | FTS5 tables: `text` plus `material_id`/`number` or `message_id` | Full-text search over every page and every non-system message. A message's attached file names are indexed with its words. Messages stored before migration 4 are indexed once, by code, right after it runs. |
| `deadlines` | `id`, `course`, `item`, `status`, `planning_due_at`, `settled_due_at`, `updated_at` | Never deleted. `cancelled` is a status, set only by the evidence rules. |
| `claims` | `id`, `deadline_id`, `message_id`, `due_text`, `due_at`, `basis`, `direction`, `quote`, `weight` | Every claim stays, so the evidence can be shown and replayed. |
| `details` | `id`, `course`, `message_id`, `quote`, `summary` | Things said that matter, with who said them. Class updates are kept here (`summary` = `class_update`), so alerts and briefs can show them with what was said before. |
| `deliveries` | `id`, `kind` (`alert`, `morning`, `before_class`, `friday`, `brief`, `reply`), `sent_at`, `text`, `telegram_message_id`, `run_id` | Everything sent to the student, on Telegram or, for judges, in the terminal. |
| `model_calls` | `id`, `run_id`, `purpose`, `model`, `prompt_tokens`, `completion_tokens`, `reasoning_tokens`, `ms`, `cache_hit`, `cache_key` | Cost and speed, per call. |
| `model_cache` | `cache_key` PK, `response` (JSON) | Same prompt, same answer, no new call. Mock mode reads only from here. |
| `runs` | `id`, `started_at`, `ended_at`, `status`, `trace_path` | |

**Migrations** (`store/db.py`, tracked by SQLite's `user_version`):
1. All the tables.
2. `materials.added_at`.
3. Indexes on `claims` (deadline and message), `deadlines` (course and item), `deliveries` (kind and time) and `materials` (course).
4. Reading (Layer 1): the reading columns on `materials`, the `pages` and `notes` tables, and the `page_index` and `message_index` search tables. Then a backfill indexes every stored message. On Isreal's real store (32,336 messages) the migration and backfill took about a second.
5. Cases (Layer 2): the `cases` and `case_steps` tables. A page that backs a deadline is stored as a message with `source` `library` and id `page:<file>:<page>`, so it can be an ordinary claim. It's kept out of message search.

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
| `tool_call` · `tool_result` · `tool_error` | A tool is asked to act, and what happened. `library.file` results carry how the file was read and what changed; `library.notes` results carry the topics kept and every note thrown away, with why. |
| `guard_blocked` | A tool refused an action (wrong recipient, path outside the library, the alert cap). |
| `delivery` · `delivery_failed` | An alert, brief or reply is sent, or failed to send (retried once, then the run carries on). |
| `sort_failed` | The model failed on a batch. The batch is retried later, up to 3 times. |
| `case_opened` · `case_started` | A case is opened for a deadline, or starts a run (with why, when it's running again). |
| `case_plan` · `case_step` | The planner's plan, whenever it changes, and the one-sentence reason for each step. The step's tool call and result follow as `tool_call` and `tool_result` (or `tool_error` when code refused it), with `tool` set to `case.<name>`. |
| `case_ready` · `case_blocked` · `case_stopped` | A case ends: the kit is written, it couldn't make progress (with why), or the kill switch stopped it mid-step. |
| `class_update` · `rerouted` | A class update is kept, with whether it's confirmed and whether it alerts now or waits for the brief; a "change" about a class (not a deadline) is rerouted to class updates. |
| `brief_skipped` | A brief more than an hour late (the clock jumped) is skipped, not sent late. |
| `student_command` | `/start`, `/status`, `/brief` or `/stop` from the student. |
| `claim_unmatched` · `file_failed` · `source_error` | A claim with no course or kind of work; a file that couldn't be filed; a Telegram error. |

Every trace line passes through `privacy.redact_secrets` before it's written, so anything shaped like a key or token (a Telegram bot token, `sk-…`, a Meta `LLM_…` key, a bearer header) becomes `[redacted]`.

Real traces hold classmates' words, so they stay in `.homing/traces/`. Only traces from the made-up class are copied to the committed `traces/` folder.
