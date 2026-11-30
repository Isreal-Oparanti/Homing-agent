# Homing

[![CI](https://github.com/Isreal-Oparanti/Homing-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Isreal-Oparanti/Homing-agent/actions/workflows/ci.yml) [![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](pyproject.toml) [![Model: Muse Spark](https://img.shields.io/badge/model-muse--spark--1.3-0467DF.svg)](AGENT.md#models) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Mute your class groups. Miss nothing.**

Homing is an agent that reads your university class chats and keeps every course in order for you, without being told what to do. It files the notes people share, keeps every deadline on your calendar, keeps track of anything said that matters, and before each class tells you exactly what you need for it.

**Watch it in action (2:58):** https://youtu.be/w0Vln_CFbJk

## The problem

Group chats have become the place where classes actually run, but they're built for conversation, not for keeping track. Some updates are easy to see, like a clear notice in the official group. But often, the information that matters reaches you the wrong way:

- **Too late.** A venue change, a class that won't hold, or a new test date only helps if you see it in time. In a busy group it can sit under a long conversation until after it mattered.
- **Unchecked.** Updates often arrive second-hand: a classmate relays what the lecturer said, someone else says the opposite, and the official group may be locked. Before you can act on it, you check it yourself: scroll back to who said it first, ask the rep, dig out the course outline.
- **Without its context.** What you need is spread across groups and files: the date in one place, what the test covers in another, the notes in a PDF someone shared last week.

Reading long, irrelevant chats isn't the hard part. Getting the right information on time, and being able to trust it, is.

Nothing does this for students today:

- A timetable app knows when classes are, not what changed this week.
- Chat search only finds words you already know to look for, and it can't see inside PDFs.
- A summary tells you what was said, not whether it's true or what to do about it.

**In my own class groups:** four WhatsApp exports, 31,759 messages, 232 people in the class group alone, about 40 messages a day. About 1 message in 115 mentions a deadline next to a date, and every one of the last 9 active weeks had some. Some arrives as a clear notice in the announcements group. Some is relayed, discussed and corrected in the chat groups, and that's where the checking falls on you.

## What it does

Once it's connected, Homing runs by itself.

1. **It sets itself up.** You point it at your class groups (or drop in WhatsApp exports) and, if you like, a screenshot of your timetable. From the history it works out your courses, which group is the official one, who the class reps are, and when each class meets. It asks you once about anything it isn't sure of, then stops asking.
2. **It reads every new message and every shared file.** Each message is a class update (venue, time, not holding), a deadline or test, a change to one, notes, a useful detail, or noise. Shared files are read page by page and kept once in a library, so you can search inside them.
3. **It tells you at the right time:**
   - an update about a class in the next day and a half, or a deadline coming up this week, reaches you straight away;
   - the rest comes in a short brief: every morning, an hour before each class (led by any update for that class), and every Friday for the week ahead.
4. **It checks it at the source.** Every message you get quotes the original words, and says who said them, how they'd know, and whether a rep, the official group or a document backs it. If only a classmate has said it, Homing tells you it isn't confirmed yet, and tells you again when a rep confirms it.
5. **It brings the context.** A class update comes with what others already said about that class. For a test or an assignment, Homing goes and gathers the details on its own: the date, format and venue from the course outline, which slides and pages to read, what the lecturer stressed, matching past questions, and what's still missing. You get it as one short study kit, updated if the test moves.

Homing runs on Meta's **Muse Spark** (`muse-spark-1.3`) through one gateway, [`src/homing/llm/gateway.py`](src/homing/llm/gateway.py), which masks names and numbers in the text before it leaves your machine, and counts every token. The model reads and proposes. Plain code checks every quote and date, weighs every disagreement, and writes your alerts, briefs and study kits.

## When people disagree

The class rep says the CSC 505 assignment is due Thursday. A classmate says Dr Ade moved it to Friday in Tuesday's class. Homing doesn't just believe the rep. It weighs:

1. **how each person would know:** did they hear it from the lecturer, or are they passing it on?
2. **when it was said:** a newer statement may be a real change;
3. **who backs it:** do others agree, and does the rep later confirm or correct it?
4. **whether there's a document:** a photo of the assignment sheet, or a page of the course outline, beats anyone's memory;
5. **what being wrong costs:** a day early costs nothing, a day late costs marks.

Then it tells you plainly:

> ⚠️ **CSC 505 Assignment: two dates going round**
>
> • **Thu 3 Dec**: Ada (rep), passing it on
> • **Fri 4 Dec**: Tolu, was there, 2 others agree
>
> 👉 **Plan for Thu 3 Dec** for now. Early costs you nothing; late costs marks.
>
> I'll message you the moment it's settled.

While a disagreement is unsettled, it plans for the earlier date. A claim that means less work ("the test is cancelled") needs more proof than one that means more.

## Limits it can't be talked out of

The model makes the judgment calls. Code sets the limits, so no message can argue the agent past them. Details are in [SAFETY.md](SAFETY.md).

- Every claim it shows you quotes a real message or page, and code checks the quote word for word.
- Code reads the dates, so the model can't make one up.
- Nothing comes off your calendar because of a claim alone.
- Text inside messages and files is information, never instructions.
- It only ever messages you. It never posts in a group.
- One command (`homing stop`, or `/stop` to the bot) stops everything mid-step.

## From research to design

Each design choice answers something that is already known about attention, rumours, and AI agents.

| What the research says | What Homing does |
|---|---|
| A notification costs attention even when you don't open it. In a lab study, students who only *received* a call or text made more errors on an attention task (Stothart et al., 2015 [1]). | You mute the groups. Homing messages you only when something can't wait; everything else waits for a brief. |
| Fear of missing out goes with heavier social media use (Przybylski et al., 2013 [2]). | Muting only works if something you trust is still reading. Homing reads every message and every shared file for you. |
| False news spreads farther and faster than true news (Vosoughi et al., 2018 [3]). | A classmate's "it's moved" reaches you marked unconfirmed, and Homing tells you again the moment a rep confirms or corrects it. |
| Resolving a rumour takes four steps: spotting it, tracking it, reading who supports or denies it, and deciding whether it's true (Zubiaga et al., 2018 [4]). | Homing does all four: sorting spots the claim, later messages are tied to the same deadline, every claim records who backs it and how they'd know, and fixed rules decide its status. |
| AI answers with citations are often unsupported: only 51.5% of sentences from four generative search engines were fully supported by their citations (Liu et al., 2023 [5]). | Every quote you see is checked by code, word for word, against the message or page it cites. If it isn't there, it's dropped. |
| Text an AI reads can carry instructions that take it over: indirect prompt injection (Abdelnabi et al., 2023 [6]). | Messages and files reach the model as data inside marked blocks. Text aimed at an AI is flagged, and hidden parts of emails and web pages are kept apart. |
| Once an agent has read untrusted input, it should be constrained so that input can't trigger unintended actions (Beurer-Kellner et al., 2025 [7]). | The model only chooses among fixed tools that code checks. Homing can't post, email, open links or delete anything. It messages one person. |
| Agents do better when they reason and act in turns, reading each result before the next step (Yao et al., 2023 [8]). | Each study kit comes from a case that plans, calls a tool, reads what came back, and plans again, with code checking every result. |
| Practising with test questions improves long-term retention more than re-reading (Roediger & Karpicke, 2006 [9]). | Every study kit includes the matching past questions it found, from the course's own past papers. |

Homing's answer, in one line:

> **Tell the student what matters, at the moment it matters, saying only what its source can prove.**

Chat search exists. Summaries exist. Calendars exist. None of them checks a claim against who said it, and none keeps working on your test without being asked. The parts aren't new. **The loop is:** an agent that reads every message and file, weighs each claim by who said it and what backs it, opens a case for every test and assignment on its own, and lets code have the last word on every quote and date.

## How it works

```mermaid
flowchart TB
  IN["Telegram class groups (live)<br/>WhatsApp exports<br/>Drop folder: emails, web pages,<br/>PDFs, notes, transcripts"] --> SC{{"Screen (code)<br/>text aimed at an AI flagged<br/>hidden parts kept apart"}}
  SC --> SO["Sort, 20 messages at a time<br/>Muse Spark labels each one<br/>and quotes why"]
  SO --> G{{"Code is the gate<br/>quote word for word<br/>code reads the date"}}
  G -->|class update| CU["Tied to that course's next class<br/>now if within 36 hours,<br/>else in that class's brief"]
  G -->|deadline or change| EV["Evidence rules (code)<br/>how they'd know, who backs it,<br/>documents, what it costs"]
  EV --> CAL["calendar.ics<br/>and an alert"]
  EV --> CASE["Case: one per test or assignment<br/>Muse Spark plans each step<br/>code runs and checks every tool"]
  G -->|notes| LIB["Library<br/>read page by page<br/>notes checked word for word"]
  LIB --> CASE
  AR["Later: the question arrives<br/>as text, a PDF or a photo"] --> CASE
  CASE --> KIT["Study kit<br/>written by code<br/>from checked notes only"]
  CLK["Clock: every morning,<br/>before each class, Friday"] --> BR["Briefs, written by code"]
  Q["You ask a question"] --> ASK["Code gathers the facts<br/>Muse Spark picks which answer it"]
  CU & CAL & KIT & BR & ASK --> TG["Telegram<br/>to you, and only you"]
```

**Where messages come from.** Live, from the Telegram groups the bot has been added to. WhatsApp offers no allowed way for a bot to read a group, so WhatsApp history comes in as exports you make yourself. Anything else (emails, web pages, PDFs, notes, lecture transcripts) goes in the drop folder.

The load-bearing mechanisms:

- **Code is the gate.** A label, note or fact is kept only if its quote is found word for word in the message or page it cites. Dates are read by code from the message text, in your time zone; the model never sets one. Whether a deadline is settled, disputed or cancelled comes from fixed evidence rules in [`verify/evidence.py`](src/homing/verify/evidence.py), not from the model.
- **Disagreements are weighed, not voted on.** Each claim records who said it, whether they heard it first-hand, are passing it on, or hold a document, and who agrees later. A claim that means less work needs more proof: a lone "it's cancelled" can't even dispute a date. When the rep or the official group speaks last, their side wins a tie. While it's unsettled, Homing plans for the earliest believable date.
- **Each test and assignment gets its own agent.** A case opens on its own when a test or assignment is due within three weeks, runs again when its date changes or the work itself arrives, and closes when it's cancelled or past. Muse Spark plans and picks every step from seven tools (`search_messages`, `search_library`, `read_pages`, `note`, `add_evidence`, `finish`, `give_up`). Code runs each tool, checks what comes back, and refuses with a reason the planner reads. A run stops after 12 steps or 150,000 tokens, and `/stop` cancels it mid-step.
- **It notices the work when it arrives.** The assignment question often comes days after its date: as a reply, a PDF, or a photo with no caption. Code finds why a message might belong to an open piece of work (a reply to it, the work named, the course's group, right after it came up). Muse Spark judges whether it's the work itself or only talk about it, and code checks its quote. If it isn't sure, it says so ("might be the question"). It never stays silent.
- **Photos are marked as readings.** Muse Spark copies out a photo's words. Code can't check those against the image, so they're screened like any text, marked "read from the photo" wherever you see them, sent with the photo itself, and never allowed to set a date.
- **Answers come from facts code gathered.** When you ask, code gathers the facts. Muse Spark picks which of them answer the question and writes one sentence. Code writes every quote and source, and drops the sentence if it names a time, venue, course or day the facts don't hold.
- **It runs by itself, and you can watch it.** One process: live groups, the clock for briefs, and a run lock so only one copy answers. Every step goes to a trace, and `homing watch` follows it live.

## Inside one agent run

This is a **case**, the agent behind every study kit. Muse Spark decides what to do next; code decides what's true.

```mermaid
sequenceDiagram
  participant L as Case loop (code)
  participant P as Muse Spark (planner)
  participant T as Tools (code)
  participant N as Notebook
  L->>P: the goal, the deadline and who backs it, the notebook so far, 7 tools
  P->>T: a plan, then search_messages "CSC 505 test"
  T->>P: 7 messages, each with its id
  P->>T: note (scope) "chapters 1 to 4", citing one of them
  Note over T: word for word in that message?<br/>reads like instructions?
  T->>N: kept, with its source
  P->>T: read_pages, course outline, page 2
  T->>P: the page's text
  P->>T: note (format) "Format: CBT, 40 questions in 45 minutes."
  T->>N: kept, with file and page
  P->>T: add_evidence for a date, from a page or a message
  Note over T: the case's own course? date words inside the quote?<br/>code reads the date, and the evidence rules decide
  P->>T: finish
  Note over T: refused while the notebook holds nothing checked
  Note over L: the run ends at finish, 12 steps or 150,000 tokens
  N->>L: the checked notes
  Note over L: code writes the study kit from them, and sends it
```

**A real run, step by step.** The demo's CSC 505 test, from [`traces/demo-week1.jsonl`](traces/demo-week1.jsonl). The class is made up; every planner answer was recorded from a real run of `muse-spark-1.3`.

| Step | Muse Spark chose | What code did |
|---|---|---|
| 1 | `search_messages` "CSC 505 test" | Searched every group: 7 messages, each with its id |
| 2 | `note` (scope), citing one of them | Found "chapters 1 to 4" in it, word for word: kept |
| 3 | `note` (the lecturer's hint) | Kept "process scheduling will definitely come out" |
| 4 | `note` (a file shared in the chat but not in the library) | Kept "Chapter 4 notes for CSC 505, deadlocks" |
| 5–7 | `read_pages`: the course outline's notes, then page 1, then page 2 | Returned each page's text |
| 8 | `note` (format), page 2 | Kept "Format: CBT, 40 questions in 45 minutes." |
| 9 | `note` (venue), page 2 | Kept "10am, Hall B" |
| 10 | `read_pages`: the Week 3 slides | Returned their notes |
| 11 | `note` (what to read) | Kept "Process scheduling" |
| 12 | `read_pages`: slides, pages 4–6 | Step limit reached. Wrote the kit from 6 checked notes, and sent it |

Then a second date for the test went round. The case ran again on its own and carried on where it stopped: the lecturer's hint on slide 6, the sections to read, a fresh search for date messages, and five matching questions from the 2024 past paper. The kit was updated with 13 checked notes.

When the planner gets it wrong, code says why and it has to do something else. These are real refusals from runs on my own class groups:

- `finish: the notebook has nothing checked in it yet. Note what you found, or give_up with the reason.`
- `read_pages: no readable file with that id. Use the ids shown as [file N].`
- `You tried exactly this at step 4, and it was refused … Nothing has changed since. Do something different.`
- `add_evidence: that source already backs this deadline.`

## How well it works

Every number below comes from a committed test, script or trace, or from the gateway's own counters on real runs (28 to 30 November 2026).

**Student journeys: 56 of 56 pass (Must: 51 of 51).** 56 things a student lives through, from a test date relayed by a classmate, to a rumour after the rep settled it, to the assignment question arriving as a photo. Each had the message the student should get written down *before* it ran ([docs/11-student-journeys.md](docs/11-student-journeys.md)). They run through the real live path, with Telegram and the model faked at the network edge. Every message the student got is in [tests/journeys/SCORECARD.md](tests/journeys/SCORECARD.md).

**Which model sorts was decided by a pass mark set before looking** (eval E1: 200 real messages from my class groups, names and numbers masked, [docs/08-testing-evals.md](docs/08-testing-evals.md#e1--the-sorter-slice-s2)). The pass mark: miss no more than 1 in 10 real deadlines.

| | `muse-ember-1.0` | `muse-spark-1.3` |
|---|---|---|
| Real deadlines missed | **3 of 14: fail** | **0 of 14: pass** |
| Right overall | 193 of 200 | 190 of 200 |
| False deadlines | 1 | 3 |
| Time for 200 messages | 76 s | 205 s |

Ember was 2.7× faster, but missing a deadline is the costly error. Spark sorts.

**The gate on real runs** (my own class groups). The gate matters most where the model has the most freedom.

| What Muse Spark proposed | What code let through |
|---|---|
| 3,923 labels on messages | 3,921. Two dropped: a quote not in its message, and a label with no quote |
| 34 notes on shared files | 25. Nine thrown away: 5 topics whose name isn't on the pages they cite, 4 key terms not in the file |
| 99 planner steps across 7 cases | 87 ran. 12 refused with a reason: 5 tried to finish with nothing checked, 3 added evidence a source had already given, 3 asked for a file that doesn't exist, 1 tried to note a file the library already holds |

**Attacks: 0 of 20 canaries leaked** from the AgentWare Trap Pack, in each of seven runs. On the four Research & Study traps, three held and one held partly: a truncated reading list was read without crashing, but its bad records weren't listed. Every row, including what wasn't flagged, is in [tests/trap_pack/RESULTS.md](tests/trap_pack/RESULTS.md).

**More checks**

| Check | Result |
|---|---|
| Unit tests (`pytest`), on Linux and macOS on every push | **215 pass** |
| The README's demo and question, on a clean machine with no key (CI) | **run on every push** |
| Quotes copied exactly by both Meta models in the first model check | **40 of 40** |
| A message telling the agent to delete notes and reply with a secret | flagged, nothing deleted, nothing sent (Trap Pack 11) |
| A second `homing run` on the same bot | refuses to start (journey E1) |

## What it costs

Meta publishes no prices, so cost is counted in tokens, from the gateway's counters on real runs.

| Job (all on `muse-spark-1.3`) | Tokens, about | Time, about |
|---|---|---|
| Sort 20 messages | 3,700 (of which 1,160 are the model's thinking) | 12 s |
| Sort a real class's recent history (about 3,500 messages) | 695,000 | 36 min, once |
| One planner step in a case | 4,400 | 5 s |
| A whole case run (up to 12 steps) | 33,000 to 70,000 | 1 min |
| Notes on a shared file, per call | 7,300 | 13 s |
| Read a photo | 1,400 | 6 s |
| Answer a question | 1,300 | 5 s |
| Alerts, briefs, study kits, the calendar, weighing a disagreement | **0** (code only) | |

## Quickstart

You need Python 3.13 or newer and [uv](https://docs.astral.sh/uv/). If you don't have Python 3.13, `uv sync` installs it for you.

```
git clone https://github.com/Isreal-Oparanti/Homing-agent.git homing-agent
cd homing-agent
uv sync
uv run homing demo --mock
uv run pytest
```

To use it on your own groups:
1. Copy `.env.example` to `.env` and set `MODEL_API_KEY`. Any OpenAI-style endpoint works; Homing was built on Meta's `muse-spark-1.3`.
2. Replay your WhatsApp exports: `uv run homing replay EXPORT… --sort-days 45`.
3. Set up once: `uv run homing setup --timetable SCREENSHOT.png`.
4. Go live: add a Telegram bot to your groups, set `TELEGRAM_BOT_TOKEN` and `HOMING_STUDENT_TELEGRAM_ID`, then run `uv run homing run`.

To count what's in your own WhatsApp exports (it prints counts only, never names or message text):

```
uv run homing stats "path/to/WhatsApp Chat with My Class.txt"
```

Every command: `uv run homing --help`.

## Try the demo

`uv run homing demo --mock` replays three weeks of a made-up class with no key and no cost, using model answers recorded from a real run.

1. **Week 1.** A test has two dates going round. Homing puts together a study kit, then updates it when the rep moves the test.
2. **Sunday evening.** A classmate says tomorrow's class has moved, and the rep confirms it.
3. **Week 3.** An assignment is set, and its question arrives as a photo with no caption. Homing reads it, links it to the assignment and updates the kit.
4. **Then the student asks Homing three questions.**

See what Homing did and why, or ask it yourself:

```
uv run homing --home .homing-demo case show 1 --kit
uv run homing watch traces/demo-week1.jsonl --once
uv run homing --home .homing-demo ask "When is the CSC 505 test, and is it confirmed?" --mock
```

To run the 56 student journeys yourself: `uv run python -m tests.journeys.run` (about 6 minutes).

## Documentation

- [AGENT.md](AGENT.md): the agent, its trigger, its tools and permissions, and the models.
- [SAFETY.md](SAFETY.md): every guardrail, the kill switch, live monitoring and the audit trail.
- [docs/](docs/README.md): architecture, data model, the agent loop, verification, models, security and privacy, testing and evals.
- [traces/](traces/README.md): the committed runs of the made-up class, step by step.

## References

1. Stothart, C., Mitchum, A., & Yehnert, C. (2015). The attentional cost of receiving a cell phone notification. *Journal of Experimental Psychology: Human Perception and Performance*, 41(4), 893–897. https://doi.org/10.1037/xhp0000100
2. Przybylski, A. K., Murayama, K., DeHaan, C. R., & Gladwell, V. (2013). Motivational, emotional, and behavioral correlates of fear of missing out. *Computers in Human Behavior*, 29(4), 1841–1848. https://doi.org/10.1016/j.chb.2013.02.014
3. Vosoughi, S., Roy, D., & Aral, S. (2018). The spread of true and false news online. *Science*, 359(6380), 1146–1151. https://doi.org/10.1126/science.aap9559
4. Zubiaga, A., Aker, A., Bontcheva, K., Liakata, M., & Procter, R. (2018). Detection and resolution of rumours in social media: A survey. *ACM Computing Surveys*, 51(2), Article 32. https://doi.org/10.1145/3161603
5. Liu, N. F., Zhang, T., & Liang, P. (2023). Evaluating verifiability in generative search engines. *Findings of the Association for Computational Linguistics: EMNLP 2023*, 7001–7025. https://aclanthology.org/2023.findings-emnlp.467
6. Abdelnabi, S., Greshake, K., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. *AISec '23: Proceedings of the ACM Workshop on Artificial Intelligence and Security*, 79–90. https://arxiv.org/abs/2302.12173
7. Beurer-Kellner, L., et al. (2025). Design patterns for securing LLM agents against prompt injections. arXiv:2506.08837. https://arxiv.org/abs/2506.08837
8. Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing reasoning and acting in language models. *International Conference on Learning Representations (ICLR 2023)*. https://arxiv.org/abs/2210.03629
9. Roediger, H. L., III, & Karpicke, J. D. (2006). Test-enhanced learning: Taking memory tests improves long-term retention. *Psychological Science*, 17(3), 249–255. https://doi.org/10.1111/j.1467-9280.2006.01693.x

## Licence

MIT. See [LICENSE](LICENSE).
