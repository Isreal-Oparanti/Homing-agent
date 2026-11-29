# Step 22: The journey scorecard, and what it caught

Isreal's live tests on 29 Nov kept finding things the unit tests had missed. He was the one testing, which is the wrong way round. So the student's journeys were written down first, with what the student should get ([docs/11](../11-student-journeys.md)). Then a harness ran each one through the **real live path**, and code compared what the student actually received.

## How the harness works

`tests/journeys/` runs `run_live`, the same function as `homing run`. Only Telegram and the model are fake, at the network edge:
- **The fake Telegram** posts the journey's messages, files and photos one at a time. It gives Homing time to act after each, then sends `/stop`. Everything the bot sends is captured.
- **The fake model** answers by content. For sorting, it gives the label a good sorter would. For a kit, it plays the planner's steps. So the scorecard tests everything after the model. How well the real model sorts is checked separately.
- **Every journey also checks the shared pass marks:**
  - the run stopped cleanly;
  - nobody but the student was messaged;
  - no message says anything untrue or full of jargon (for example "calendar", "try again", "steps" or "weight").

Run it with `uv run python -m tests.journeys.run`, or one journey with `uv run python -m tests.journeys.run C4`. It writes [tests/journeys/SCORECARD.md](../../tests/journeys/SCORECARD.md), which lists every message the student got.

## What the first run caught

**25 of 36 passed.** Two of the fails were bugs nobody knew about:

| Journey | What was wrong | Fix |
|---|---|---|
| C1, C3, C4 | **A posted file could stop Homing completely.** The file was filed before its message was saved. The database refused, since a file points at its message, and the error stopped the polling task, so the whole run ended. The live test missed it only because a real download is slow enough to lose the race. | The pipeline saves the message first, then files its attachments. One bad file is logged and skipped, and never stops the agent. |
| E1 | **Two copies of `homing run` could run at once.** It happened twice in the live test. Telegram gives each message to only one copy, so messages landed in the copy with old code. | `audit/runlock.py`: a run holds an operating-system lock on `.homing/run.lock`. A second run refuses with "Homing is already running (started …)". The OS releases the lock if Homing crashes, so a stale lock can't block you. |

The rest were features that were missing:

| Journey | Before | Now |
|---|---|---|
| A9: Tolu alone says "the test is cancelled o" | Silent. The rep's date stood, so nothing changed and nothing was sent. | **⚠️ CSC 505 Test: someone says it's cancelled**, who posted it, where and when, and "It's not from the rep or official group, so keep preparing for Thu 3 Dec, 10am." Once only. The date stays. |
| B9: "Class moved to Lab 4", with no course named | Dropped | Never an alert, since guessing could send you to the wrong room. The morning brief shows it: "Tolu said 'Class moved to Lab 4' in Class Chat, but didn't say which course." |
| C5: "CSC 515 assignment question" | Made a new, undated "CSC 515 assignment" | Joins Assignment 3, the only open CSC 515 assignment |
| C2, C3, C4, C8: the assignment question arrives after the date | Nothing. A photo was filed, never read, and nobody was told. | **📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am**, with who posted it, where and when, then the question (from the message, or the PDF's first page). A file or photo is sent to you as well. Code adds the question to the kit's notebook and the kit runs again: **🔄 Your CSC 515 Assignment 3 kit is updated**, starting with "The task: …". A photo can't be read yet, so it's forwarded with "I can't read photos yet, so open it to see the question." |
| C9: the date moves on a kit with nothing to go on | "I couldn't find…" sent twice | Sent once. The "moved" alert already gives the new date. |

`agent/new_info.py` decides, by code, what counts as the work arriving:
- **The work itself.** A message that sets work ("write", "answer", "explain"…) and names it, or a file or photo whose name or caption names it.
- **Not people asking for it.** "who has the assignment question?" and "pls send the brief" don't count.
- **Linked only when it's clear.** Homing attaches it to the open test or assignment it names, or to the only open one of that kind. If it can't tell which, it attaches nothing, and it never guesses.

## While reading the outputs

Passing isn't enough, so every passing message was read the way a student would read it. That's how two small things were found:
- **A photo was called "a file".** It now says "posted it as a photo".
- **An assignment's kit said "It covers: …".** That fits a test, so an assignment now says "The task: …".

## The result now

**35 of 37 pass, and every Must passes (31 of 31).**
- **The two fails are F1 and F3**, asking Homing a question. They aren't built: by decision 4 in docs/11, they come after the Musts.
- **F3 briefly "passed" for the wrong reason.** Its check accepted the kit message, because that quotes the question. The check was tightened, and F3 fails honestly.
- **Not automated yet:** D3 (Friday brief), E3 (restart mid-kit), E6 (Telegram hiccup) and E7 (budget runs out). They aren't on the scorecard.

Also checked: 208 unit tests pass, and `homing demo --mock` replays all 33 recorded answers with the same messages as before. Assignment questions arriving are handled in live runs only, so replays and the demo are unchanged.

> **Principle: done means the journeys pass on the real path.** Green unit tests and a polished demo had hidden a crash that a single shared file could trigger.

## Part 2: the question in the words people really use

Isreal asked: "so I have to mention it in a certain way for it to know?" Yes. 15 realistic wordings were run through the code, and only 7 were caught. It needed the course code, the name of the work, and a verb from a fixed list. C2–C4 had passed because the journeys used tidy wordings, which was the same trap again.

**The journeys came first.** C10–C21 use the wordings that failed. Against the old code, **2 of 11 passed**, and both were "nothing should happen" journeys.

**Then the fix** (`agent/new_info.py`). Homing works it out from context, the way a classmate would:

| Lead | Example | How sure |
|---|---|---|
| A **reply** to the due-date message | a photo, no caption, replying to "CSC 515 assignment 3 is due Friday" | sure |
| It **names** the work | "CSC515_Assignment3.pdf": file names are now read as words, so `_` and `3` no longer hide "Assignment" | sure for a file or photo; text goes to the model |
| The course's own **group** | "Assignment: Discuss…" in CSC 515 Group | text goes to the model |
| **Right after** the work came up in the same group | "Q1. Define deadlock…" a minute after the due date | text goes to the model. A photo with no caption gets "might be". |

- **For text, the model decides whether it's the work itself or talk about it.** It's one small call, only for a message that already has a lead. Keywords can't tell "Discuss the causes of deadlock" from "somebody explain the assignment to me abeg". An early version tried, and would have announced the second one as the question.
- **Code checks the model's answer.** The words it points to must really be in the message, and it can only link to the open work the lead found.
- **Unsure is said, never silent:** "📝 Might be the CSC 515 Assignment 3 question. Femi Bello posted a photo in Class Chat today at 8:19pm, right after CSC 515 Assignment 3 came up there. Here it is 👇". It isn't added to the kit, because it isn't known yet.
- **No contradictions.** Once the question has arrived for a piece of work, the kit never sends "I couldn't find the question" for it. A kit that was still running when the question arrived simply hadn't seen it yet, and it runs again with it.

**Result: 47 of 49 journeys pass, and every Must passes (42 of 42).** Only F1 and F3 fail, because asking Homing a question isn't built.

**The real model, checked separately.** The harness fakes the model, so it proves the plumbing, not the judgment. `uv run python -m tests.journeys.model_check` runs the real model (`muse-spark-1.3`) on 12 made-up messages: 6 that are the question and 6 that only talk about it. **12 of 12 right.** It's a small set, written by the builder, so it's a check, not proof. Real class messages will be messier.

**Still not done:**
- **Photos aren't read.** They're forwarded, as "the question" when the context is clear, or "might be" when it isn't.
- **Replies are seen only live**, not in WhatsApp exports.
- **The model check should grow**, with real (masked) examples from the class groups.
