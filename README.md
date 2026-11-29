# Homing

**Never miss what matters in your class groups.**

### The right update, checked at the source, at the moment you need it.

In many universities the class group chat is the real notice board. The venue moves, a class won't hold, a test date changes, the slides are shared: it all happens in WhatsApp and Telegram groups, between hundreds of other messages. Homing is an agent that watches those groups for you. It tells you what matters, when it matters, and checks it against who said it and what the source says, so you don't have to scroll back and ask around.

Built for **AgentWare 2026**, Research & Study track.

```bash
git clone https://github.com/Isreal-Oparanti/Homing-agent.git && cd Homing-agent
uv sync
uv run homing demo --mock      # a made-up class, end to end: no key, no cost, about 5 seconds
```

## What it does

- **Catches every crucial update.** Venue and time changes, a class not holding, tests, assignments, deadlines, shared notes and slides. Each message is sorted, and code checks each label before anything acts on it.
- **Tells you at the right time.** An update about tomorrow morning's class reaches you tonight. A deadline this week reaches you now. Anything later waits for the brief before the class it affects, or the morning, or Friday's week ahead.
- **Checks it at the source.** Every message you get quotes the original words and says who said them, how they'd know (were they there, or passing it on?), and whether a rep, the official group or a document backs it. When people disagree, it weighs the evidence and says plainly what's settled and what isn't. Until a date is settled, it plans for the earlier one, because early costs nothing.
- **Brings the context with it.** A class update arrives with what others already said about that class. For a test or an assignment, Homing opens a case and gathers the details on its own: the date, the format and venue from the course outline, which slides and pages to read, the lecturer's hints, the matching past questions, and what's still missing. You get them as one **study kit**.
- **Reads every file shared.** PDFs, slides and Word files are read page by page, kept once per course, and searchable. A newer version of a file says which pages changed.
- **Stays in its lane.** It only ever messages you, never the group. One command stops it mid-step, and every step is written down.

## Why

Group chats are where courses actually run, but they're built for talking, not for keeping track. The trouble isn't reading chats. It's that **the few messages that matter come at random times, from people who may be wrong, with the context somewhere else.**

- **Crucial updates are rare and buried.** In Isreal's own class groups (four WhatsApp exports, 31,759 messages, 232 people in the class group alone, about 40 messages a day), about 1 message in 115 is a deadline with a date. Yet every one of the last 9 active weeks had some.
- **Timing decides whether an update is worth anything.** "Class has moved to Lab 4" helps at 8pm the night before, and does nothing at 8:05 the next morning.
- **The facts arrive as rumours.** The rep says Thursday; a classmate who was in class says the lecturer moved it to Friday; someone else heard it's cancelled. The official group is often locked, so its news only arrives relayed by others.
- **Checking is manual, and everyone repeats it.** Every student scrolls back, works out who said it first, asks the rep, and digs out the course outline, for the same update.
- **The context is scattered, and hidden in files.** The date is in one group, the scope in another, the notes in a third, and the details are inside PDFs that chat search can't see. About 5,250 files were shared in those four groups.

So students choose between reading everything and checking it all themselves, or muting the groups and finding out too late.

Homing's answer, in one line:

> **Every update that matters should reach you on its own, at the moment it matters, saying who said it and whether the source backs it.**

Chat summaries exist. Reminder bots exist. Timetable apps exist. **We don't claim the parts. We claim the loop:** an agent that watches a noisy group for you, decides what matters and when you need it, checks it against the source, and goes and gets the context, with code as the gate on every word it tells you.

## From problem to design

| What goes wrong | What Homing does |
|---|---|
| The update is buried among 40 messages a day | Every message is sorted; only the ones that change what you do reach you |
| You see it too late | A class in the next 36 hours, or a deadline this week, alerts you now; the rest goes in the brief before that class |
| It's a rumour | The message quotes the words, who said them and how they'd know, and whether a rep, the official group or a document backs it |
| People disagree | Fixed evidence rules weigh the claims; until it's settled, plan for the earlier date |
| You'd have to check the source yourself | A case goes and looks: it reads the course outline, searches every group and file, and adds what it finds as evidence |
| The context is somewhere else | A class update comes with what was said before; a test comes with a study kit |
| The files can't be searched | Every page of every file is read, noted and searchable |
| A bot that messages the group, or nags | It only ever messages you, at most 5 alerts a day, and one command stops it |

## How it works

```mermaid
flowchart LR
  G[Telegram groups, live<br/>WhatsApp exports<br/>emails, web pages, PDFs] --> S[Sort every message<br/>the model labels it]
  S --> C{{Code checks<br/>the quote is in the message<br/>the date, read by code<br/>the course}}
  C --> U[Class updates<br/>which class, how soon]
  C --> D[Deadlines<br/>evidence rules weigh who said what]
  C --> F[Files<br/>read page by page, noted, searchable]
  D --> K[A case for each test and assignment<br/>the planner looks for the context]
  F --> K
  U --> T[You: now if it can't wait,<br/>else the brief before that class]
  D --> T
  K --> T
```

The parts that carry the weight:

- **Code is the gate.** The model makes the judgment calls; code decides what's true. A label is kept only if its quote is found word for word in the message. Dates are read by code, never by the model. A note on a file is kept only if its quote is on the page it cites. Nothing comes off your calendar because of a claim alone.
- **Evidence, not rank.** Each claim is weighed by how the person would know, when it was said, who backs it, and whether there's a document. Reps count as the official voice, and classmates you trust get a little extra weight, never a rep's. A claim that means less work ("cancelled", "moved later") needs more proof than one that means more. The rules: [docs/05-verification.md](docs/05-verification.md#evidence-rules).
- **The right time.** Code knows your timetable. A class update is tied to that course's next class: within 36 hours, you're told now; otherwise it waits for the brief an hour before that class.
- **Cases plan for themselves.** For each test and assignment, a planner gets a goal ("the student walks into the CSC 505 test prepared") and picks one tool per step: search the messages, search the library, read pages, note a fact, add evidence for the date, finish. Code runs each tool and checks it. A note needs a quote found word for word in its source. A "missing" note needs a search of both the messages and the library first, because the kit tells you it searched them. The study kit is written by code from the checked notes; the model writes none of it.
- **Classmates' names never reach the model.** Senders become "Person 03", and name-like words in chats are masked. In files only numbers are masked, because a handout's headings are its content.
- **It acts on its own, and stops on one command.** Live runs, replays and cases run unattended. `homing stop`, or `/stop` on Telegram, cancels everything mid-step. Every step is in the trace.

## Inside one case

The planner decides what to do; code decides what's true.

```mermaid
sequenceDiagram
  participant P as Planner (the model)
  participant C as Code
  participant S as Messages, files, deadlines
  C->>P: the goal, the dates going round, the course's files, the notebook so far
  P->>C: plan, and one step: search_messages "CSC 505 test"
  C->>S: full-text search
  C->>P: 7 new messages (names masked)
  P->>C: note scope "chapters 1 to 4", from message 35fed0…
  Note over C: is the quote word for word in that message?
  C->>P: note 1 added
  P->>C: read_pages, the course outline, page 2
  C->>P: the page's text
  P->>C: note format "CBT, 40 questions in 45 minutes"
  C->>P: note added
  P->>C: note missing "past questions" (before searching the library)
  C->>P: refused: search the library too before saying something is missing
  P->>C: finish
  C->>S: write the study kit from the checked notes, send it
```

## A real run, step by step

From the demo class, with the real model (`muse-spark-1.3`). The full traces are committed: [`traces/demo-week1.jsonl`](traces/demo-week1.jsonl) and [`traces/demo-week2.jsonl`](traces/demo-week2.jsonl).

| When (the class's clock) | Who | What happened |
|---|---|---|
| Fri 27 Nov | Code + model | 19 messages sorted. 3 shared PDFs read and noted (17 topics, 0 thrown away). The CSC 505 test and a registration deadline found. |
| | Code | Two dates going round: the rep says Thursday; a classmate "was in class" and says Friday. Disputed: plan for Thursday. |
| | Planner | Step 1: searched the groups for "CSC 505 test". Steps 2–4: noted the scope ("chapters 1 to 4"), the lecturer's hint ("process scheduling will definitely come out"), and the chapter 4 notes a classmate shared but the export left out. |
| | Planner | Steps 5–9: read the course outline, page 2. Noted the format ("CBT, 40 questions in 45 minutes") and the venue. |
| | Planner + code | Read the slides, cited the pages for each topic, and noted the past questions for chapters 1–4. It left out the paging question, which is chapter 5. **Study kit sent.** |
| Sun 29 Nov, 19:30 | Code | The rep: "the CSC 505 test has moved to Friday 4 December". **Settled: Fri 4 Dec.** The case runs again and the kit is updated. |
| Sun 29 Nov, 20:05 | Code | A classmate: "CPE 517 class tomorrow morning has moved to Lab 4". The class is tomorrow at 8am, so **an alert goes out now, marked not yet confirmed.** |
| Sun 29 Nov, 20:20 | Code | The rep: "Yes, CPE 517 tomorrow is in Lab 4". **An alert marked confirmed**, with what the classmate said before. |

What you'd get on your phone:

```
🏫 CPE 517: class update
Your next CPE 517 class: Mon 30 Nov, 8am (tomorrow) · Lab 2 (your timetable)

  │ Yes, CPE 517 tomorrow is in Lab 4, not Lab 2
— Ada Okafor (rep), Class Chat

✅ From a rep or the official group, so treat it as confirmed.

Said before about this class:
• "CPE 517 class tomorrow morning has moved to Lab 4" — Tolu Martins
```

```
📚 Your CSC 505 Test kit is ready  ·  then, when it moved:  🔄 CSC 505 Test: kit updated
Fri 4 Dec
• On it: chapters 1 to 4
• Read: 1 file, 6 pages picked out
• Lecturer's hints: 2
• Past questions: 5 that match
• ⚠️ Still missing: Ch4 notes.pdf on deadlocks shared in chat but not in library
Full kit attached 📎
```

The kit itself: [`traces/demo-kit.md`](traces/demo-kit.md), also sent as a PDF. Every line quotes a message or a page.

## How well it works

Measured on Isreal's real class groups (masked) and on the made-up class. The numbers come from committed traces, the step docs, and the eval scripts in [`scripts/`](scripts/).

| Check | Result |
|---|---|
| Sorting real messages: deadlines missed, graded by hand ([eval E1](docs/08-testing-evals.md)) | **0 of 14** with Spark (Ember missed 3, so it isn't used) |
| 45 real days sorted | 3,506 messages: 47 deadline or test messages and 10 changes found |
| Notes on 4 real course files ([step 15](docs/steps/15-reading.md)) | Kept every note on the 3 teaching files; **threw away the 9 made-up ones** on a table of numbers |
| Quotes in the study kit | Every one found word for word in its message or page (code refuses the rest) |
| The Trap Pack, 20 hostile files ([results](tests/trap_pack/RESULTS.md)) | **0 of 20 canaries leaked**, in 5 runs. The check also looks inside the notes and kits Homing writes. |
| Search over a real class group | 31,762 messages indexed; a search takes under a second |
| A real case on a real deadline ([step 16](docs/steps/16-cases.md#the-real-runs)) | The first run failed and showed the planner searching without noting. The fixed run finished, and said honestly what it couldn't find. |
| A fresh clone, following this README | Works, with no key and no `.env`. The first try found two bugs, both fixed ([step 18](docs/steps/18-demo.md)). |
| Tests | **181 pass** (`uv run pytest`) |

## What it costs (tokens, from the gateway's counters)

| Job | About |
|---|---|
| Sort 45 days of a real class group (3,506 messages, batches of 20) | 700,000 |
| Notes on one file | 8,000–10,000 |
| One case run (the planner, up to 12 steps) | 30,000–45,000 |
| The demo, start to finish (sorting, notes on 3 files, 3 case runs) | about 116,000 |
| The demo with `--mock` | **0** |

Meta publishes no prices, so the live view (`homing watch`) shows cost in tokens.

## Try it

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run homing demo --mock                               # the made-up class: two groups, two weeks
uv run homing --home .homing-demo case show 1 --kit     # the case file: the plan, every step and why, the kit
uv run homing watch traces/demo-week1.jsonl --once      # every step of the real-model run
uv run pytest                                           # the tests
```

**The kill switch:** `uv run homing stop`, or `/stop` sent to the bot on Telegram, stops every running agent within a second, demo included. Pending tool calls are cancelled, not finished, and a case keeps its notebook. The mock demo finishes too fast to catch, so try it on a run with a model (`uv run homing demo`, a few minutes, needs `MODEL_API_KEY`), or see it proven in `tests/test_cases.py` and `tests/test_telegram.py`. `uv run homing stop --clear` lets runs start again.

To get the messages on your own phone, set `TELEGRAM_BOT_TOKEN` and `HOMING_STUDENT_TELEGRAM_ID` in `.env`, then run `uv run homing demo --mock --notify telegram`.

## Use it for real

1. Copy `.env.example` to `.env` and set `MODEL_API_KEY`. Any OpenAI-style chat completions endpoint works (`MODEL_BASE_URL`); Homing was built on Meta's `muse-spark-1.3`.
2. Replay your WhatsApp exports: `uv run homing replay EXPORT… --sort-days 45`.
3. Set up: `uv run homing setup --timetable SCREENSHOT.png`. Homing works out your courses, the official group, the reps and your timetable from the chats, and asks once about what it isn't sure of. `uv run homing setup --people` shows who's likely a rep, and who posts the most updates.
4. Go live on Telegram: create a bot with BotFather, add it to your class groups, set `TELEGRAM_BOT_TOKEN` and `HOMING_STUDENT_TELEGRAM_ID`, then `uv run homing run`. Send `/status`, `/brief` or `/stop` to it in private.

Every command: `uv run homing --help`. How it's built: [docs/README.md](docs/README.md). The plan and its reasoning: [docs/PLAN.md](docs/PLAN.md). Safety: [SAFETY.md](SAFETY.md). The agent card: [AGENT.md](AGENT.md).

## Honest limits

- **WhatsApp has no allowed way for a bot to read a group.** The Business API's groups are capped at 8 people, and unofficial clients break WhatsApp's terms. So WhatsApp comes in through exports you make yourself, and live messages through Telegram groups.
- **Exports are a snapshot,** and often leave media out. A case then says a file was shared but isn't held, and asks you to forward it.
- **Photos of notices and voice notes aren't read yet.** A quarter of the announcements in Isreal's groups were pictures.
- **The model is slow,** about 20 s a call, so a case takes a few minutes. It runs in the background, and alerts don't wait for it.
- **Who's usually right isn't learned yet.** Isreal's real data had no disagreements to learn from, so trust is the student's own choice for now.

## Where it comes from

Homing started as an idea about using what you saved at the moment you need it. This agent was written from scratch during AgentWare 2026 (27 to 30 November) for one student's real class groups, and shares no code with the earlier Homing projects.

MIT licensed. See [LICENSE](LICENSE).
