# 10 · Build slices

How we build Homing, piece by piece. Times are UTC (Lagos is UTC+1). Kickoff was **Fri 27 Nov 18:00**, and code freeze is **Mon 30 Nov 18:00**.

**Re-planned Sat 28 Nov, afternoon: plan v2.** S0–S10 below are layer 0, finished. The rest is built in layers ([PLAN §10](PLAN.md#10-scope-build-order-and-cut-lines)). Each layer is finished, with tests and a step doc, before the next starts, and a layer that can't be finished is cut, not half-shipped.

| Layer | What | Priority | Checkpoint | Status |
|---|---|---|---|---|
| 0 | S0–S10 below: watching, sorting, checks, deadlines, library, briefs, live Telegram, Trap Pack, live view | done | — | **done** |
| 1 | Reading: text by page, search, checking against what you hold, checked notes, the reading brief | must | CP-A, Sat 28 23:00 | **done Sat 28** ([step 15](steps/15-reading.md)) |
| 2 | Cases: the planner, its tools, the case file, the study kit | must | CP-B, Sun 29 12:00: one case end to end on the demo class | **done Sat 28** ([step 16](steps/16-cases.md)) |
| 3 | Who to believe: all the reps, then trusted classmates | must / should | | **done Sat 28** ([step 17](steps/17-people.md)) |
| 4 | Revision sessions in free time, nudges, re-planning | cut | | **cut Sat 28** (see PLAN change log) |
| 5 | Judgeable: demo class, mock mode, README, fresh-clone test (was S11–S12) | must | Feature freeze, Sun 29 18:00 | **done Sat 28** ([step 18](steps/18-demo.md)) |

Isreal records the video and submits (was S13), Sunday evening or Monday, by Mon 30 Nov 16:00 UTC.

The earlier re-plan (Sat 28 Nov, 11:45 UTC: everything finishes Sunday night) is replaced by the checkpoints above.

**A slice** is a piece of work that ends in something you can see working on real data. It's never "half the backend". Each slice lists:
- what it builds;
- **Done when:** the check we run on real data;
- **Proved by:** the tests that must pass;
- **If late:** what to drop first.

## How we work every slice

1. Read the slice and the docs it links.
2. Build it with its tests.
3. Run the **Done when** check on real data, not mocks.
4. Update the docs it touched, resolve its **(confirm)** marks, and write its step doc in `steps/`.
5. Commit with a conventional message. Push only when Isreal says so.

## Overview

| ID | Slice | Day | Hours | Priority | Status |
|---|---|---|---|---|---|
| — | Repo, docs, WhatsApp reader, `homing stats` | Fri 27 | — | P0 | **done** |
| S0 | Model check | Sat 28 | 0.5 | P0 | **done** ([results](06-models.md#s0-results-28-nov-20-made-up-class-messages-scriptssmoke_modelspy)) |
| S1 | Foundations: config, store, trace, gateway, clock, replay | Sat 28 | 4 | P0 | **done** ([step 3](steps/03-foundations.md)) |
| S2 | Sorter + eval E1 | Sat 28 | 3 | P0 | **done**: Spark sorts ([E1](08-testing-evals.md#e1--the-sorter-slice-s2), [step 4](steps/04-sorter.md)) |
| S3 | Verify: quotes, dates, injection, policy | Sat 28 | 3 | P0 | **done** ([step 5](steps/05-checks.md)) |
| S4 | Library | Sat 28 | 1.5 | P0 | **done** ([step 6](steps/06-library.md)) |
| S5 | Deadlines, evidence rules, calendar | Sat 28 | 3 | P0 | **done** ([step 7](steps/07-deadlines.md)) · **CP1 met Sat 10:00** |
| S6 | Setup (plug and play) | Sun 29 | 3 | P0 | **done Sat 28** ([step 8](steps/08-setup.md)); Isreal answered the one question |
| S7 | Telegram live, alerts, kill switch | Sun 29 | 4 | P0 | **done Sat 28**, live-tested on @homing_agent_bot ([step 9](steps/09-live-telegram.md)) |
| S8 | Briefs and the fast clock | Sun 29 | 2.5 | P0 | **done Sat 28** ([step 10](steps/10-briefs.md)) |
| S9 | Drop folder + Trap Pack | Sun 29 | 3 | P0 | **done Sat 28**: 0 of 20 canaries leaked; our track 3 held, 1 partly ([results](../tests/trap_pack/RESULTS.md), [step 11](steps/11-trap-pack.md)) |
| — | Review pass: reliability, secrets, debt | Sat 28 | — | P0 | **done** ([step 12](steps/12-review.md)) |
| — | Review pass 2: layers 1–5 and class updates | Sun 29 | — | P0 | **done** ([step 20](steps/20-review-2.md)) |
| S10 | Live view (`homing watch`) | Sun 29 | 1 | P0 | **done Sat 28** ([step 13](steps/13-live-view.md)) |
| S11 | Made-up class + mock mode | Mon 30 | 3 | P0 | |
| S12 | Fresh-clone test, final README, traces, results | Mon 30 | 2 | P0 | |
| S13 | Demo video and submission | Mon 30 | 2 | P0 | |
| X1 | Reading photos of notices | after CP2 | 1.5 | P1 | |
| X2 | Answering the student's questions | after CP2 | 2 | P2 | |
| X3 | Voice notes | after CP2 | 1.5 | P2 | |

## Checkpoints (go / no-go)

| When | Must be true | If not |
|---|---|---|
| **CP1 · Sat 28, 23:00** | A replay of one real export runs end to end: checked sortings, deadlines with statuses, `calendar.ics` and a trace | Simplify the evidence rules to agree or disagree, and keep going |
| **CP2 · Sun 29, 18:00 (the cut line, hour 48)** | A live run on the Telegram test group: message → decision → alert, briefs on the fast clock, and `/stop` works | No extras. Record the demo from a replay if Telegram is flaky. |
| **CP3 · Mon 30, 12:00** | A fresh clone runs in mock mode in under 15 minutes by the README | Cut anything that isn't the demo path |

---

## Saturday 28: the core, on real data

### S0 · Model check
- **Estimate:** 0.5h · **Depends on:** the Meta key in `.env` (done)
- **Builds:** `scripts/smoke_models.py`, which calls Ember and Spark with JSON-schema output, and Spark with an image (a timetable screenshot). It prints the tokens, the time and whether the JSON is valid.
- **Done when:** we know whether Ember does JSON schema and images, and what `max_tokens` a 20-message batch needs.
- **If late:** never skip it.

### S1 · Foundations
- **Estimate:** 4h
- **Builds:**
  - `config.py`;
  - `store/db.py` with the [tables](02-data-model.md#tables);
  - `audit/trace.py`;
  - `llm/gateway.py`: masking, cache, budget, retries, accounting;
  - `clock.py`;
  - `sources/replay.py`;
  - `agent/loop.py` with sources → queue → pipeline (store only).
- **Done when:** `homing replay <real exports>` stores every message once, writes a trace, and a second replay adds nothing.
- **Proved by:** store dedupe; gateway cache hit; masking round trip; the budget stop.
- **Result (28 Nov):** 10,371 messages from the three real exports were stored in 5.4 s. The second replay stored 0. The trace has 10,373 lines. All 39 tests pass.

### S2 · Sorter + eval E1
- **Estimate:** 3h, plus Isreal's grading
- **Builds:** `agent/sort.py`, `llm/prompts/sort.md`, the sort schema, and `scripts/eval_sort.py` (200 masked messages → a grading sheet).
- **Done when:** Isreal has graded both models, and we've picked `MODEL_SORT` against the [pass mark](08-testing-evals.md#e1--the-sorter-slice-s2).
- **If late:** grade 100 messages, not 200.

### S3 · Verify
- **Estimate:** 3h
- **Builds:** `verify/quotes.py`, `dates.py`, `injection.py`, `policy.py`, and **stronger masking**. E1 showed that names written inside message text, and matric numbers like `MEE/2021/007`, reached the model unmasked. Mask matric numbers, and names in lists, before S3 is done.
- **Done when:** sortings on the real export are checked, and the dropped ones are traced with their reason.
- **Proved by:** the date golden table; quote edge cases; policy blocks.

### S4 · Library
- **Estimate:** 1.5h
- **Builds:** `tools/library.py`: dedupe by sha256, versions, `library/<COURSE>/`.
- **Done when:** real lecture PDFs from Isreal's phone, dropped in three times, are kept once and filed under the right course.

### S5 · Deadlines, evidence, calendar
- **Estimate:** 3h
- **Builds:** `verify/evidence.py`, `tools/calendar.py`, claims → deadlines, `agent/judge.py` (the dispute wording).
- **Done when:** the real export produces a deadline list that Isreal checks against his memory, and the CSC 505 Thursday-or-Friday case gives `disputed`, with Thursday as the planning date.
- **Proved by:** every rule in [05](05-verification.md#evidence-rules).
- **If late:** skip the judge wording, and use a code template with the quotes.

## Sunday 29: running by itself

### S6 · Setup
- **Estimate:** 3h · **Depends on:** S2
- **Done when:** on the real exports, it names the courses, the official channel and the rep, and Isreal agrees, or one question fixes it.

### S7 · Telegram live, alerts, kill switch
- **Estimate:** 4h · **Depends on:** a bot from BotFather with privacy mode off, a test group, and Isreal's Telegram user id (Isreal)
- **Builds:** `sources/telegram.py`, `tools/notify.py`, `agent/alerts.py`, `audit/killswitch.py`.
- **Done when:** a message posted in the test group leads to an alert in Isreal's DMs within 30 s, and `/stop` cancels a run mid-model-call. The trace shows both.

### S8 · Briefs and the fast clock
- **Estimate:** 2.5h
- **Done when:** with the clock at 1,000× speed, the morning, before-class and Friday briefs arrive in order, with correct dates and checked quotes.

### S9 · Drop folder + Trap Pack
- **Estimate:** 3h · **Depends on:** the Trap Pack download (Isreal, from the kickoff email)
- **Done when:** every Trap Pack input has a row in `tests/trap_pack/RESULTS.md`.

### S10 · Live view
- **Estimate:** 1h
- **Done when:** `homing watch` in a second terminal shows each step, tool call and decision with its reason, plus tokens used so far, as it happens.

## Monday 30: make it judgeable

### S11 · Made-up class + mock mode
- **Builds:** `demo/class/`, a semester of invented chats with a few real-feeling conflicts, and a recorded model cache for `--mock`.
- **Done when:** `homing replay demo/class --mock` runs with no key and produces the same trace every time.

### S12 · Fresh-clone test and evidence
- **Done when:** a clean clone, following only the README, reaches a working mock run in under 15 minutes, timed. The traces and Trap Pack results are committed. The README holds the real numbers and the cost of a test run.

### S13 · Demo and submission
- **Done when:**
  - the video is 3 minutes or less and shows one unattended run plus the kill switch;
  - the repo is public;
  - the form is submitted by 16:00 UTC.
