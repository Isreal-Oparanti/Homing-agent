# AGENT.md

## Track

Research & Study.

## The job

Keep each of a student's courses in order from the class group chats. It files the notes, keeps the deadlines and the useful details, and briefs the student before each class. After a one-time check with the student, it runs unattended.

| | |
|---|---|
| **Trigger** | A new message in a connected Telegram group, a new file in the drop folder, or the clock (the morning brief, the evening before each class, Friday). |
| **Job** | Decide what the message is, update that course's library, deadlines and details, and weigh any disagreement. |
| **Result** | Files in the course library, an updated calendar file (`.ics`), and a Telegram message to the student. |

## How it's built

```
inputs                      one record shape                 decisions                    actions
WhatsApp exports ──┐                                     ┌─ what is it? (Claude) ──┐    ┌─ file the note in the library
Telegram groups  ──┼──► Message: channel, sender, ───────┤                         ├───►├─ add or mark a deadline
drop folder      ──┘    time, text, attachments          └─ weigh claims (code     │    └─ send a brief to the student
(emails, web pages,                                          + Claude) ────────────┘
 PDFs, transcripts)              every step ──► audit trail (traces/<run-id>.jsonl)
```

The loop is ordinary Python. A model is called for the parts that need judgment: what a message is, how two claims compare, and how to word a brief. It's called through any OpenAI-style chat completions endpoint, with JSON-schema output. Code owns the loop for two reasons. The limits in [SAFETY.md](SAFETY.md) are enforced outside the model, and a judge can run the whole thing locally with one key of their own, or with a free local model.

### Modules (`src/homing`)

| Module | What it does | Status |
|---|---|---|
| `records.py` | The one record shape every input becomes | built |
| `sources/whatsapp.py` | Reads WhatsApp exports: Android and iPhone, `.txt`, `.zip` or a folder | built |
| `stats.py` | Counts messages, documents and course codes in exports | built |
| `privacy.py` | Masks names and phone numbers for traces and samples | built |
| `sources/telegram.py` | Live group messages, and messages to and from the student | planned |
| `sources/drop_folder.py` | Emails, web pages, PDFs and transcripts | planned |
| `classify.py` | Decides what each message is | planned |
| `library.py` | Per-course notes, de-duplicated and versioned | planned |
| `deadlines.py` | Claims, evidence and the calendar | planned |
| `briefs.py` | Morning, before-class and Friday briefs | planned |
| `setup.py` | Works out the courses, official group, rep and timetable | planned |
| `guards.py` | Quote check, date parsing, recipient allowlist | planned |
| `audit.py`, `monitor.py`, `killswitch.py` | Audit trail, live view, stop | planned |

## Tools and permissions

| Tool | It can | It can't |
|---|---|---|
| Read inputs | Read connected groups, exports and the drop folder | Post anywhere |
| File a note | Write into `library/<course>/` | Write outside the library folder |
| Update the calendar | Add a deadline, or mark one disputed or confirmed | Delete a deadline because someone claimed something |
| Message the student | Send to the one Telegram user id in `.env` | Message anyone else |
| Ask the student | Ask during setup, once for each thing it's unsure of | Keep asking after setup |

## Models

- Built and tested with Meta's models through `https://api.meta.ai/v1`:
  - `muse-ember-1.0` sorts every message (fast and cheap, thousands of calls);
  - `muse-spark-1.3` weighs disagreements and writes the briefs (a few calls a day).
- Any OpenAI-style chat completions service works instead. Set `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_SORT` and `MODEL_JUDGE` in `.env`.
- No fine-tuning.

## Data

Real class chats stay on the student's machine. Exports are read from a folder outside the repo (`HOMING_DATA_DIR`). The demo and the committed traces use a made-up class.
