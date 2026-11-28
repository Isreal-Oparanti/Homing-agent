# 01 · Architecture

## Summary

Homing is **one Python process**, `homing run`. Inside it:

- **Sources** turn every input into the same `Message` record: Telegram groups (live), the drop folder (files), and replays of exports or the made-up class (on a fast clock).
- **The pipeline** stores each message, screens it, has a model sort it, checks the model's answer in code, and acts.
- **Tools** are the only things that act: the library, the calendar and messages to the student. Each one enforces its own limits.
- **The scheduler** sends briefs on the clock.
- **The control** stops everything when the kill switch fires.

Everything durable lives in **SQLite** (`.homing/homing.db`). Library files and the calendar file live on disk beside it. Every step is written to a **trace** (JSONL). The model is reached through one **gateway** that speaks the OpenAI-style chat completions format.

```mermaid
flowchart LR
  subgraph Inputs
    TG[Telegram groups<br/>long polling]
    DF[Drop folder<br/>emails · pages · PDFs · transcripts]
    RP[Replay<br/>WhatsApp exports · made-up class]
  end
  subgraph Run["homing run (one process)"]
    Q[Inbox queue]
    P[Pipeline<br/>store → screen → sort → verify → act]
    S[Scheduler<br/>morning · before class · Friday]
    K[Control<br/>kill switch]
  end
  M[Model gateway<br/>OpenAI-style endpoint]
  DB[(SQLite<br/>messages · deadlines · materials)]
  LIB[(Library files<br/>calendar.ics)]
  TR[(Trace JSONL)]
  ST[Student on Telegram]
  W[homing watch<br/>live view]

  TG --> Q
  DF --> Q
  RP --> Q
  Q --> P
  P <--> M
  P --> DB
  P --> LIB
  P --> ST
  S --> ST
  P --> TR
  S --> TR
  K -.cancels.-> P
  K -.cancels.-> S
  TR --> W
```

## Why this shape

| Choice | Reason |
|---|---|
| One process, no web app | A judge must run it in under 15 minutes. There's no server to deploy and no front end to build in 70 hours. The student's interface is Telegram. See [ADR 0001](adr/0001-stack.md). |
| SQLite, not Postgres | Nothing to install. One file to delete for a fresh start. Enough for one student. |
| asyncio tasks for sources, pipeline and scheduler | The kill switch cancels every task at once, so pending model or Telegram calls are cancelled, not finished. |
| Any OpenAI-style model endpoint | We build on Meta's API with leftover credit, and judges use whatever key they have, a free local model, or mock mode. See [ADR 0002](adr/0002-model-access.md). |
| Tools are the only code that acts | Limits such as "only the student", "never delete on a claim" and "only inside the library" are enforced in one place each, in code. See [ADR 0003](adr/0003-proof-rule.md). |
| Telegram for live, exports for history | WhatsApp has no allowed bot access to groups. See [ADR 0004](adr/0004-platform-rules.md). |
| A trace file per run | The judges read what the agent did, and "the trace wins" over the README. The live view simply follows the trace. |

## Commands

| Command | Does |
|---|---|
| `homing demo [--mock] [--notify console\|telegram] [--speed N] [--record]` | The made-up class end to end, in its own folder (`.homing-demo`, emptied each run, and only if `homing demo` made it). Week 1: files read and noted, deadlines found, a case planned, a kit written. Week 2: the test moves, the case runs again. `--mock` replays recorded model answers (`demo/class/recorded.jsonl`): no key, no cost. **Built.** |
| `homing --home DIR …` | Any command, on another Homing folder: `homing --home .homing-demo case show 1 --kit`. `homing stop` and `homing watch` already cover the demo's folder too. **Built.** |
| `homing stats PATH…` | Counts messages, documents and course codes in exports. Prints no names or text. **Built.** |
| `homing setup [--timetable IMG…] [--set K=V] [--finish]` | Works out the courses, official group, rep and timetable from the stored chats, and asks the student once about only the unsure items. `--finish` locks it. **Built.** |
| `homing replay PATH… [--speed N] [--sort-days N] [--notify console\|telegram] [--linger-hours N]` | Feeds exports through the same pipeline, in time order. `--speed 0` (the default) runs as fast as possible. `--sort-days` sorts recent messages with the model. `--notify` sends alerts, and with `--speed` above 0 also briefs, on the replay's clock. With `--mock` (S11), model answers come from a recording, so no key is needed. **Built.** |
| `homing drop FOLDER [--home DIR]` | Runs emails, web pages, PDFs, notes, data files and transcripts through the pipeline, then reports per file and checks for leaked canaries. **Built.** |
| `homing run` | The live agent: Telegram groups, alerts, briefs on the clock, `/start`, `/status`, `/brief`, `/stop`. **Built.** |
| `homing deadlines [--evidence] [--rebuild] [--mask]` | Lists deadlines with a plain explanation. `--rebuild` recomputes them from the checked labels. **Built.** |
| `homing library add FILE… [--course C] [--notes]` | Files study materials under their course, reads each one page by page, and checks it against what's held: a repeat (same bytes or same words), a newer version (and which pages changed), or new. `--notes` also writes checked notes. **Built.** |
| `homing library read [--notes] / show NAME / list` | Reads files filed before reading existed, shows a file's notes, or lists the library with what each file covers. **Built.** |
| `homing case list / run [ID…] [--deadline N] [--all] [--mock] [--notify console\|telegram] / show ID [--kit] [--mask]` | Cases: for each test, exam or assignment, the planner works towards "the student walks in prepared". It searches, reads, notes checked facts, can settle the date from a file, and ends with a study kit written by code. `show` is the case file: the plan, every step and why, the notebook. Live runs and `homing replay --cases` open and re-run cases on their own. **Built.** |
| `homing search WORDS… [--in files\|groups] [--course C] [--mask]` | Full-text search inside every file and every message Homing holds, best match first. **Built.** |
| `homing watch [TRACE] [--all] [--once]` | The live view: follows the newest run's trace in a second terminal. Each step gets one line (labels, decisions with their reason, tool calls, sends, refusals), plus a running tally of messages, labels, decisions, sends, blocks and tokens. **Built.** |
| `homing stop [--clear]` | The kill switch. `--clear` lets runs start again. **Built.** |

## Core flows

### 1. A new message

```mermaid
sequenceDiagram
  participant G as Telegram group
  participant P as Pipeline
  participant M as Model
  participant C as Code checks
  participant T as Tools
  participant S as Student
  G->>P: message
  P->>P: store, dedupe, screen (injection flags)
  P->>M: sort (batched, names masked)
  M-->>P: kind, course, quote, fields
  P->>C: quote in text? dates parse? course known?
  C-->>P: accepted / dropped (logged)
  P->>T: library.file / deadlines.add_claim / details.add
  T->>T: evidence rules → settled or disputed
  T-->>S: alert, only if it can't wait
```

### 2. Setup (once)

1. Read every message in the history (replay without acting).
2. Count course codes, senders and channels in code. Ask the judge model to propose the official group, the rep and the timetable from those counts, with quotes.
3. Code checks the quotes and turns the proposals into a **profile**, each item marked sure or unsure.
4. One Telegram message to the student: the guesses, and the unsure items as numbered questions. Answers are stored. After that the ask tool is switched off in code.

### 3. Briefs (on the clock)

- **Morning, 07:00 local:** today's classes from the timetable, what's due in the next 7 days, new notes since yesterday.
- **Before each class, 60 minutes ahead (confirm):** what to bring or hand in for that class, the latest notes, open disputes.
- **Friday, 18:00:** the week ahead.

Briefs are built by code templates from the database (`agent/briefs.py`), so every class, date and file in a brief is one Homing holds. No model is involved. The scheduler sends each brief at its time on the agent's clock. A brief missed by more than an hour, because the clock jumped, is skipped rather than sent late. `/brief` on Telegram sends the morning brief now. A replay with `--notify console` or `--notify telegram` and `--speed` above 0 sends alerts and briefs on the replay's clock.

## Vocabulary

Use these names in code, the database and messages to the student.

| Term | Meaning | Code name |
|---|---|---|
| Message | One message from any source | `Message` |
| Channel | A group or folder a message came from | `channel` |
| Course | A course the student takes, such as CSC 505 | `course` |
| Profile | What setup worked out: courses, official channel, rep, timetable | `profile` |
| Sorting | The model's label for a message, checked by code | `sorting` |
| Material | Notes, slides or past questions in the library | `material` |
| Claim | One message's statement about a deadline, with its evidence | `claim` |
| Deadline | Something due, built from its claims | `deadline` |
| Detail | A useful fact worth keeping, with who said it | `detail` |
| Alert | A message to the student that can't wait | `alert` |
| Brief | A scheduled message: morning, before class, Friday | `brief` |
| Run | One start-to-stop of the agent | `run` |
| Trace event | One line in a run's trace | `trace event` |

## Status values (canonical)

| Thing | Values |
|---|---|
| Sorting `kind` | `material` · `deadline` · `change` · `class_update` · `detail` · `noise` |
| Claim `basis` | `first_hand` · `passed_on` · `document` · `unknown` |
| Claim `direction` | `more_work` · `less_work` · `neutral` |
| Deadline `status` | `settled` · `disputed` · `cancelled` · `past` · `undated` |
| Brief `kind` | `morning` · `before_class` · `friday` |
| Run `status` | `running` · `stopped` · `finished` · `failed` |

## Design principles

1. **Proof or silence.** Anything shown as fact carries a quote that code found in the message. Code decides labels and statuses; models only propose.
2. **Only tools act, and each tool guards itself.**
3. **Every step leaves a trace event.** If it isn't in the trace, it didn't happen.
4. **Privacy by routing.** Names and numbers are masked before text goes to a model. Real traces never leave `.homing/`.
5. **Stop means stop.** Cancel, don't finish.
6. **Small modules.** No file over about 400 lines.

## Folder layout

See [09-dev-workflow.md](09-dev-workflow.md#repository-layout).
