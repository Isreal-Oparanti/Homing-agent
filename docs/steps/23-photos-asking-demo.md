# Step 23: Photos are read, the student can ask, and the demo shows it

Isreal asked for the next three things that move the score, and the scoring guide decided the order. Judges clone the repo, run `homing demo --mock` and read the trace; they don't use Telegram. So each new piece had to show up in the demo, or it would score nothing.

| Criterion | Weight | What this step adds |
|---|---|---|
| Autonomy | 30% | The kit re-plans by itself when the question arrives later, as a photo |
| Usefulness | 25% | Photos of the question are read. The student can ask "is the test confirmed?" and get the answer with its source. |
| Reliability | 20% | Answers quote sources that code checked. A photo's words are marked "read from the photo". |
| Demo | 10% | Week 3 of the made-up class shows all of it, and three questions are asked at the end |

The journeys came first ([docs/11](../11-student-journeys.md), C22–C24 and F1–F5). Against the old code: **0 of 7 passed.**

## Photos are read (`reading/photo.py`, `agent/arrivals.py`)

First, a check that the model can read a photo at all: it copied a made-up assignment sheet word for word, and called it an assignment. Then:
- **A photo is filed, then the model copies out its words.** They're kept as the photo's page, so search, notes, kits and the question detection all work on them.
- **A photo's words are the one thing code can't check against the source.** So they're labelled "What I read from the photo:", the photo itself is always sent too, and the words are screened for text aimed at an AI, like any file.
- **Once read, the words decide it.** An uncaptioned photo of the sheet right after the due date is "the question is out", not "might be" (C23). A joke photo is nothing (C24).

Live runs and replays now share one module (`arrivals.py`), so the demo behaves exactly like the bot. A file is checked when its own message is sorted, in posting order, so the rep's due date just before it has always been handled first.

## The student can ask (`agent/ask.py`)

On Telegram, any private message from the student that isn't a command is a question. In the terminal, it's `homing ask "…"`.

```
You: Has anyone posted the CPE 517 assignment question?
💬 Yes, Kemi Bello posted the CPE 517 Assignment 2 question in Class Chat today at 12:16pm.

Kemi Bello (trusted) posted the question in Class Chat today at 12:16pm:
  │ CPE 517: Computer Architecture Assignment 2 … Q1. Explain the difference between RISC and CISC…
```

How the answers stay true:
- **Code gathers the facts:** the timetable, class updates, deadlines with the claim behind each, the question once it's out, and files.
- **The model only picks** which facts answer the question, and writes one sentence. It sees classmates' names masked.
- **Code writes every quote and source itself**, and drops the model's sentence if it names a time, venue, course or day that isn't in the facts it picked (`tests/test_ask.py`).
- **If nothing answers it, it says so:** "I haven't seen anything about that in your groups yet."

## The demo: week 3

`demo/class/week3` adds Monday 30 Nov to the made-up class:

| Time | Who | Posts | What Homing does |
|---|---|---|---|
| 12:10 | Ada (rep) | "CPE 517 assignment 2 is due Thursday by 12pm" | New deadline, confirmed. The kit can't find the question yet, and says to ask someone. |
| 12:14 | Bayo | "Please who has the question?" | Nothing: someone asking |
| 12:16 | Kemi | a photo of the assignment sheet, no caption | Reads it. "The CPE 517 Assignment 2 question is out", with what it read and the photo. The kit updates. |
| 12:20 | Tolu | "This assignment is too long o" | Nothing: talk about it |
| 18:05 | Femi | "I heard the CSC 505 test is cancelled" | "Someone says it's cancelled… keep preparing for Fri 4 Dec" |

Then the student asks three questions, one of which Homing can't answer, and it says so. Afterwards, a judge can ask the same questions with `homing --home .homing-demo ask "…"`, without a key. The demo saves its own clock time, so "tomorrow" means the same thing it did in the demo.

**The recording is topped up, not redone.** `homing demo --record` reuses every answer already recorded, so weeks 1 and 2 replay exactly as before. Only new questions go to the real model, and answers the demo no longer asks for are dropped.

## What reading the demo caught

Each recording was read as a judge would read it. Four recordings were needed, and each found something.

**1. The wrong date for the test.** Homing told the student to "keep preparing for **Thu** 3 Dec" and answered "the test is on Thu 3 Dec and is confirmed". But the rep had moved it to Friday.
- **First diagnosis, wrong.** It looked as if Femi's lone "I heard the test is cancelled" had taken the newest-claim bonus from the rep's update. That was fixed, because an unbacked cancellation shouldn't shift the balance either. But a unit test built on *guessed* weights passed, and the demo stayed wrong.
- **The real cause**, found by rebuilding the evidence from the demo's own store. The kit planner had found the course outline ("Test 1: Thursday 3 December") and correctly added it as evidence. That made Thursday 5 and Friday 5, and a tie planned for the earlier date. Even without the rumour, it was disputed.
- **The rule was wrong, not the demo.** A person would say Friday: the rep's later "Update from Dr Ade: moved to Friday" passes on the lecturer's change, which replaces the older outline and the rep's own earlier word. Now, **when the rep or the official group speaks after everyone else, their side wins a tie and settles it** (`verify/evidence.py`). The unit test now uses the demo's real claims.

**2. A right answer thrown away.** "When is the CSC 505 test?" got "I haven't seen anything about that". The model had answered correctly but wrote the fact id as `[F2]`, with brackets. Ids are now read in any form.

**3. Last year's past questions announced as "new details on the test".** "CSC505 PQ 2024.pdf" isn't this test's content. Past questions, or files dated an earlier year, are never announced as the work (journey C25). The kit still uses them as past questions.

**4. Kits:**
- **A kit holding only a stale class venue was called "ready".** Now a kit needs something to study from (what it covers, pages, hints or past questions). Otherwise it's "I couldn't find the question… ask someone in class".
- **"Still missing: the questions" stayed after the question arrived.** New information now clears the old "missing" notes.
- **A first kit from a second run said "updated".** It now says "ready".

## The result

- **Journeys: 56 of 56 pass, and every Must passes (51 of 51).** D3, E3, E6 and E7 aren't automated yet.
- **Unit tests: 214 pass.**
- **The demo** replays from 65 recorded answers with no key. `homing --home .homing-demo ask "When is the CSC 505 test, and is it confirmed?" --mock` answers the same way, with no key.

## Limits

- **A photo's reading isn't checked word for word.** Real phone photos will be harder than the made-up sheet.
- **A replay sorts a group's messages when the week ends.** So the demo stamps alerts with the week's last time, even though each one says when it was posted. A live run sorts after 10 quiet seconds.
- **The demo's questions are recorded.** Other questions need `MODEL_API_KEY`.
