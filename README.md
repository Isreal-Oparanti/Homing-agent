# Homing

**Mute your class groups. Walk into every class and test prepared.**

Homing is an agent for university students whose courses run on WhatsApp and Telegram groups. It reads the class chats and every file shared in them. For each test, exam and assignment, it opens a **case** and plans on its own until you're ready:
- it finds out what's on it;
- it works out which pages to read;
- it notes what the lecturer stressed;
- it settles the date when the evidence allows;
- it lists what's still missing.

Then it sends you a **study kit**. When the test moves, it plans again.

Everyone else's agents read clean feeds. Homing reads the messiest source a student has, the class group chat. There the facts arrive as rumours from hundreds of people, and it works out what's true before it plans.

## See it in 3 minutes (no key, no cost)

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Isreal-Oparanti/Homing-agent.git && cd Homing-agent
uv sync
uv run homing demo --mock
```

That replays a made-up class: two groups, two weeks, three shared PDFs, and a CSC 505 test that two people date differently. The model's answers were recorded from a real run (`demo/class/recorded.jsonl`), so it needs no key. Then:

```bash
uv run homing --home .homing-demo case show 1 --kit   # the case file: the plan, every step and why, the kit
uv run homing watch                                    # every step of the newest run, from its trace
uv run pytest                                          # the tests
```

To see the kill switch, run `uv run homing demo --mock` in one terminal and `uv run homing stop` in another. Pending tool calls are cancelled, not finished. `uv run homing stop --clear` lets runs start again.

### What you'll see

The CSC 505 test is announced in the class groups. Nobody touches the keyboard after that. Homing opens a case, writes its own plan, and works through it, one checked step at a time (from the committed trace, [`traces/demo-week1.jsonl`](traces/demo-week1.jsonl)):

```
CASE       case 1: CSC 505 Test. Goal: the student walks into the CSC 505 Test prepared
PLAN       the plan, as the planner has it now:
             1. Read course outline for scope format venue date
             2. Search messages for test hints and files
             3. Search library for chapter 1-4 teaching content
             4. Read slides and note pages for each scope part
             5. Note past questions matching chapters 1-4
             6. Note missing items and finish
THINK      step 3: I need to read page 2 of the course outline to check for test date, format and venue details.
TOOL       read_pages material_id=1 pages=[2]  [case.read_pages]
THINK      step 4: Outline page 2 gives format, so I will note it first before venue and scope.
TOOL       note material_id=1 pages=[2] note_kind='format'  [case.note]
RESULT     noted (format): "Format: CBT, 40 questions in 45 minutes."  [case.note]
```

Two dates are going round, so it warns you and plans for the earlier one. When the rep says in week 2 that the test has moved, the case runs again and the kit is updated:

```
✅ Settled: CSC 505 Test is Fri 4 Dec
  │ Update from Dr Ade: the CSC 505 test has moved to Friday 4 December, same time, Hall B.
— Ada Okafor (rep), CSC 505 Announcements

🔄 CSC 505 Test: kit updated
Fri 4 Dec
• On it: chapters 1 to 4
• Read: 1 file, 6 pages picked out
• Lecturer's hints: 1
• Past questions: 5 that match
• ⚠️ Still missing: Ch4 notes.pdf on deadlocks shared in Class Chat, not in library
Full kit attached 📎
```

The kit itself ([`traces/demo-kit.md`](traces/demo-kit.md), also sent as a PDF) is written by code from checked notes only:
- the date and venue, and the format from the course outline's page 2;
- the slide pages to read for each topic;
- the lecturer's hint;
- the five past questions that match chapters 1 to 4 (the paging question is left out, because memory management is chapter 5);
- the chapter 4 notes a classmate shared, which the export left out, with a request to forward them.

Every quote in the kit was checked word for word against its message or page.

The recorded run with the real model (`muse-spark-1.3`) took about 4 minutes. The case alone used 102k tokens over 3 runs and 29 steps; sorting the messages and taking notes on the three files came on top. Mock mode replays the same 36 recorded answers in a few seconds.

## What it does

| | |
|---|---|
| **Watches** | Telegram groups live, WhatsApp exports, and a drop folder for emails, web pages, PDFs and transcripts. |
| **Sorts** | Every message: notes, a deadline, a change, a class update, a useful detail, or noise. Code checks every label's quote, date and course before anything acts on it. |
| **Reads** | Every shared file, page by page (PDF, PowerPoint, Word). It checks each against what you hold: a repeat (same bytes or same words), a newer version (and which pages changed), or new. It files each one with notes the model proposes and code checks word for word. It can search inside every file and message. |
| **Weighs** | Who said what, how they'd know, when, who backs it, and whether there's a document. The class reps count as the official voice, and classmates you trust get a little extra weight. While a date is disputed, it plans for the earliest one, because early costs nothing. |
| **Plans** | A case for each test, exam and assignment. The model picks each step (search, read, note, add evidence, finish); code runs and checks each one. The kit is written by code from the checked notes. |
| **Briefs** | The morning, an hour before each class, and Friday's reading brief. It alerts at once only when something can't wait. |

How the planning works, and why: [PLAN.md](docs/PLAN.md#4-what-an-agent-that-plans-means) and [step 16](docs/steps/16-cases.md).

## Limits it can't be talked out of

The model makes the judgment calls; code sets the limits. Details are in [SAFETY.md](SAFETY.md).
- **Every fact quotes its source,** and code checks the quote word for word: a note, a claim, a kit line.
- **Code reads every date,** and fixed evidence rules decide what's settled, not the model.
- **Nothing comes off your calendar** because of a claim alone.
- **Text in messages and files is information, never instructions.** Pages that address an AI are never sent to the model.
- **It only ever messages you.** It never posts in a group.
- **A case stops** after 12 steps or its token cap. One action (`homing stop`, or `/stop` on Telegram) stops everything mid-step.
- **Classmates' names are masked** before anything goes to a model.

All four safety pieces are built: guardrails in code, the live view (`homing watch`), the kill switch, and the audit trail (`traces/`). The Trap Pack results are in [tests/trap_pack/RESULTS.md](tests/trap_pack/RESULTS.md): 0 of 20 canaries leaked.

## Tested on a real class

Isreal's own class groups: four WhatsApp exports, 31,759 messages, 232 people in the class group alone. Names and numbers are masked before anything reaches a model, and nothing real is in this repo.
- **The deadlines are a needle in a haystack:** about 1 message in 115 mentions a deadline next to a date. Yet every one of the last 9 active weeks had some.
- **45 days sorted by the model:** 47 deadline or test messages, 10 changes, 0 deadlines missed in the graded sample ([eval E1](docs/08-testing-evals.md)).
- **Four real course files:** read (15 pages, 4 Word pages, 44 slides, 32 pages) and noted. On the three teaching files the checks kept every note. On a table of numbers they threw away the 9 made-up ones ([step 15](docs/steps/15-reading.md)).
- **A real case:** the first run failed, and showed the planner searching without taking notes. The fixed second run finished honestly, listing what was missing ([step 16](docs/steps/16-cases.md#the-real-runs)).

## Using it for real

1. Copy `.env.example` to `.env`, and set `MODEL_API_KEY`. It works with any OpenAI-style chat completions endpoint (`MODEL_BASE_URL`). It was built on Meta's `muse-spark-1.3`.
2. Replay your WhatsApp exports: `uv run homing replay EXPORT… --sort-days 45`. Then `uv run homing setup --timetable SCREENSHOT.png`. Homing works out your courses, the official group, the reps and the timetable, and asks once about anything it isn't sure of.
3. Go live on Telegram: create a bot with BotFather, add it to your class groups, set `TELEGRAM_BOT_TOKEN` and `HOMING_STUDENT_TELEGRAM_ID`, then run `uv run homing run`.

Every command: `uv run homing --help`. The developer docs: [docs/README.md](docs/README.md).

## Honest limits

- **WhatsApp has no allowed way for a bot to read a group.** The Business API's groups are capped at 8 people, and unofficial clients break WhatsApp's terms. So WhatsApp comes in through exports you make yourself, and live messages through Telegram.
- **Exports are a snapshot,** and often leave media out. A case then says a file was shared but isn't held, and asks you to forward it.
- **Photos of notices and voice notes aren't read yet,** and tables of numbers get poor notes (the checks throw the made-up parts away).
- **The model is slow,** about 20 s a call, so a real case takes a few minutes. Cases run in the background.
- **Who's usually right isn't learned yet.** Isreal's real data had no disagreements to learn from, so trust is the student's own choice for now.

## Where it comes from

Homing started as a Laravel app (a separate repository) about using what you saved at the moment you need it. This repository is a new agent, written from scratch during AgentWare 2026 (27 to 30 November) for the Research & Study track. It shares no code with the Laravel app.

## Licence

MIT. See [LICENSE](LICENSE).
