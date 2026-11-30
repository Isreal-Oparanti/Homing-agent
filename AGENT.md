# AGENT.md

## Track

Research & Study.

## The job

Never miss what matters in your class groups: the right update, checked at the source, at the moment you need it.

Homing watches a student's class group chats and catches every crucial update: venue and time changes, a class not holding, tests, assignments, deadlines, shared notes. It tells the student at the right time (now if it can't wait, otherwise in the brief before the class it affects), and checks each update against the source: who said it, how they'd know, and whether a rep, the official group or a document backs it. It brings the context with it: what others already said, and, for each test or assignment, a study kit it puts together on its own (the date, format and venue, the pages to read, the lecturer's hints, matching past questions, and what's missing). After a one-time check with the student, it runs unattended.

| | |
|---|---|
| **Trigger** | A new message or file in a connected Telegram group, a new file in the drop folder, the clock (7:00 every morning, an hour before each class, Friday at 18:00), or a question from the student. |
| **Job** | Decide what the message is, update that course's library, deadlines and details, and weigh any disagreement. For each test or assignment, run a case that gathers what the student needs, and run it again when the date moves or the work itself arrives. |
| **Result** | Files in the course library, an updated calendar file (`.ics`), a study kit for each test or assignment (Markdown and PDF), and a Telegram message to the student. |

## How it's built

```mermaid
flowchart TB
  subgraph IN[Inputs]
    TG[Telegram groups, live]
    WA[WhatsApp exports]
    DF["Drop folder: emails, web pages,<br/>PDFs, notes, transcripts"]
  end
  IN --> SC{{"Screen (code)<br/>text aimed at an AI flagged"}}
  SC --> R["One record shape<br/>Message: channel, sender,<br/>time, text, attachments"]
  R --> M["Muse Spark proposes<br/>what each message is, with a quote<br/>notes on a shared file<br/>a photo's words<br/>is this the work itself?<br/>the next step in a case<br/>which facts answer a question"]
  M --> C{{"Code decides<br/>quotes word for word<br/>dates read by code<br/>evidence rules<br/>which tool may run"}}
  C --> A["Actions (tools/ only)<br/>file into the library<br/>calendar.ics<br/>the study kit<br/>a message to the student"]
  CK[The clock] --> A
  C -.-> T[("Audit trail<br/>traces/run-id.jsonl")]
```

The loop is ordinary Python. Muse Spark is called only where judgment is needed: what each message is, what a shared file says, what a photo says, whether a new message is the work itself, which step a case takes next, and which facts answer a question. Code does the rest. It reads every date, checks every quote word for word, weighs disagreements by fixed evidence rules, writes every alert, brief and study kit, and is the only part that acts.

The model is called through any OpenAI-style chat completions endpoint, with JSON-schema output. Code owns the loop for two reasons. The limits in [SAFETY.md](SAFETY.md) are enforced outside the model. And a judge can run the whole thing locally with one key of their own, or with no key at all from the recorded model answers (`homing demo --mock`).

The full design is in [docs/01-architecture.md](docs/01-architecture.md).

### Modules (`src/homing`)

| Module | What it does | Status |
|---|---|---|
| `records.py` | The one record shape every input becomes | built |
| `sources/whatsapp.py` | Reads WhatsApp exports: Android and iPhone, `.txt`, `.zip` or a folder | built |
| `stats.py` · `privacy.py` | Counts what's in exports; masks names and numbers | built |
| `store/` · `config.py` · `clock.py` | SQLite state, settings, the real and fast clocks | built |
| `sources/replay.py` · `agent/loop.py` | Replays exports through the whole pipeline in time order; the run with its kill switch | built |
| `sources/telegram.py` · `agent/live.py` | Live group messages and files; `homing run` with `/stop` and `/status` | built |
| `agent/alerts.py` · `tools/notify.py` | What can't wait; messages only to the student (Telegram, or the terminal for judges) | built |
| `agent/briefs.py` | Morning, before-class and Friday briefs, on the agent's clock; `/brief` | built |
| `agent/messages.py` | Every message the student reads: short, friendly, bold where it matters, evidence quoted, sent as Telegram HTML. Each deadline alert says who backs the date | built |
| `agent/replies.py` | The kit messages and the bot's own replies (/status, stopped), in the same style | built |
| `sources/drop_folder.py` | Emails, web pages (hidden parts kept apart), PDFs, notes, data files, transcripts split into speaker turns; `homing drop` | built |
| `agent/` | The loop: setup, sorting, judging disputes, alerts, briefs | built |
| `tools/library.py` | Files study materials under their course and checks each against what's held: a repeat (same bytes or same words), a newer version (by name or by its pages, with which pages changed), or new. Files checked notes next to each. | built |
| `agent/cases.py` · `agent/case_desk.py` · `agent/case_tools.py` | Cases: one per test, exam or assignment. The model plans and picks each step (search messages, search the library, read pages, note a checked fact, add evidence for the date, finish); code runs each tool, checks every result and keeps the case file. Bounded by steps and tokens; the kill switch cancels mid-step. Opens and re-runs on its own when a deadline appears or changes. | built |
| `agent/class_updates.py` | Class updates (venue, time, a class not holding): tied to that course's next class on the timetable, told now if it's within 36 hours, otherwise in that class's brief; marked confirmed only when a rep or the official group sent it, with what others said before | built |
| `agent/kit.py` | The study kit, written by code from the case's checked notebook: when, what's on it, what to read (file and pages), the lecturer's hints, past questions, what's still missing. Markdown in the library, and a PDF sent to the student. | built |
| `reading/` | Reads files page by page (PDF, PowerPoint, Word, text) with zip-bomb and XML-entity guards; compares versions; notes the model proposes and code checks word for word. Photos: the model copies out the words (`reading/photo.py`), screened like any text and always marked "read from the photo", since code can't check them against the image | built |
| `agent/new_info.py` · `agent/arrivals.py` | The assignment question, a brief or a test's details arriving after the date, in any wording or as a file or photo. Code finds why it might belong to an open piece of work (a reply to the due date, the work named, the course's group, right after it came up); the model judges whether it's the work itself or talk about it, and code checks its quote. Then the student is told, gets the file, and the kit runs again with the words. Unsure is said ("might be the question"), never silent. | built |
| `agent/ask.py` · `homing ask` | The student asks ("is the test confirmed?") on Telegram or in the terminal. Code gathers the facts and writes every quote; the model only picks facts and one sentence, dropped if it names anything the facts don't. Nothing found is said plainly. | built |
| `homing search` | Full-text search (SQLite FTS5) inside every file and every message | built |
| `agent/deadlines.py` · `agent/judge.py` | Claims to deadlines; a plain explanation of each | built |
| `tools/calendar.py` | `calendar.ics`, rewritten whenever a deadline changes | built |
| `agent/sort.py` | Labels batches of 20 consecutive messages with the model | built |
| `agent/setup.py` | Works out the courses, official group, rep and timetable; asks once | built |
| `verify/` | Quote checks, date parsing, evidence rules, injection screen, policy guards | built |
| `llm/gateway.py` | One model gateway: masking, cache, budget, retries, accounting | built |
| `audit/` | Trace, kill switch, live view (`homing watch`), and a run lock so a second `homing run` refuses to start | built |

## Tools and permissions

| Tool | It can | It can't |
|---|---|---|
| Read inputs | Read connected groups, exports and the drop folder | Post anywhere |
| File a note | Write a file and its `.notes.md` into `library/<course>/`; read a file's text | Write outside the library folder; run or unpack anything beyond the parts that hold text |
| Update the calendar | Add a deadline, or mark one disputed or confirmed | Delete a deadline because someone claimed something |
| Message the student | Send to the one Telegram user id in `.env`, including the kit as a PDF from inside the library | Message anyone else; send any file from outside the library |
| Plan a case (the model) | Choose the next tool and its arguments, and keep a short plan | Act directly: every step goes through a tool that checks it, and a case stops after 12 steps or its token cap |
| Note a fact | Add a note to the case's notebook, with a quote and its source | Note anything whose quote isn't word for word in the cited message or page, or that reads like instructions |
| Add evidence for a date | Add a claim to the case's own deadline, from a page or a message, for its course | Set a date or status directly: code reads the date and the evidence rules decide |
| Ask the student | Ask during setup, once for each thing it's unsure of | Keep asking after setup |

## Models

- Built and tested with Meta's models through `https://api.meta.ai/v1`:
  - `muse-spark-1.3` does every model job at run time: sorting messages, notes on shared files, reading photos and the timetable screenshot, checking whether a new message is the work itself, planning each case, and picking the facts for an answer;
  - `muse-ember-1.0` was evaluated for sorting. It was 2.7× faster, but it missed 3 of 14 real deadlines, against Spark's 0, so it failed the pass mark set before the eval ([eval E1](docs/08-testing-evals.md#e1--the-sorter-slice-s2)).
- No other model is called at run time. Weighing disagreements, alerts, briefs and study kits are code.
- Every call goes through one gateway, `llm/gateway.py`: names and numbers in the text are masked first, answers are cached, a token budget is enforced, and every call is recorded with its tokens and time.
- Any OpenAI-style chat completions service works instead. Set `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_SORT` and `MODEL_JUDGE` in `.env`.
- No fine-tuning.

## Data

Real class chats stay on the student's machine. Exports are read from a folder outside the repo (`HOMING_DATA_DIR`). The demo and the committed traces use a made-up class.
