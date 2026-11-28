# Step 16: Cases: the agent plans for each test, exam and assignment

Layer 2 of [plan v2](../PLAN.md#4-what-an-agent-that-plans-means). Until now Homing was a pipeline: every message went through the same steps. Now each test, exam and assignment gets a **case**, with a goal: "the student walks into the CSC 505 test prepared". The model works out the steps towards that goal, and code checks every one.

**What works now:**
- **Cases open on their own** (`agent/cases.py`, the `CaseDesk`). A test, exam or assignment for a known course, due in the next 21 days, gets a case. So does an undated one that someone mentioned in the last 21 days. Live runs and `homing replay --cases` open cases when a deadline appears, and run a finished case again when its deadline changes.
- **The planner picks each step** (`CaseRunner`). Each step, the model reads the case so far and picks one tool. It also keeps a short plan and says in one sentence why it's taking the step.
- **The tools check everything** (`agent/case_tools.py`). The planner can:
  - search the messages or the library, and read pages: these tools only read;
  - **note** a fact: kept only with a quote found word for word in the cited message or page;
  - **add evidence** for the date, from a page or a message: code reads the date, and the same evidence rules as every other claim decide the status;
  - **finish**, or **give up** with a reason.
- **The study kit is written by code** (`agent/kit.py`) from the checked notebook. It covers when the test is, what's on it, what to read (file and pages), what the lecturer stressed, past questions, and what's still missing. It's saved in `library/<course>/kits/` as Markdown, and as a PDF the student gets on Telegram.
- **The case file:** `homing case show ID [--mask]` shows the goal, the plan, every step with its reason and result, and the notebook. `homing watch` shows the plan and each thought live.
- **Limits, in code:**
  - at most 12 steps and 150k tokens a run;
  - the kill switch cancels a case mid-step and keeps its notebook;
  - one unusable model answer is asked again; a second one ends the case as failed, without stopping the agent;
  - a step that was refused is turned away at once if the planner repeats it word for word;
  - one broken case never stops the rest.

**Tested for real (Sat 28 Nov):** two runs on a real deadline, see [the real runs](#the-real-runs). 163 tests pass, 8 of them new (`tests/test_cases.py`).

---

## Part 1: A pipeline against a planner

| | A pipeline (Homing until now) | A case (Homing now) |
|---|---|---|
| It's given | a message | a goal |
| Its steps | the same for every message | chosen by the model, one at a time, from what it has found so far |
| When something's missing | it carries on | it searches somewhere else, or notes what's missing |
| When the facts change | it updates one record | the case runs again, keeps what it knew, and updates the kit |
| It's done | when the steps run out | when the planner finishes, or the step or token limit is reached |

The model never acts directly. It returns JSON with its plan, its reason and **one** tool call. Code runs the tool, checks the result, writes the step to the case file and the trace, and shows the model what happened at the next step.

> **Principle: the model chooses, code checks.** The planner is free to choose any step. Nothing it says becomes a fact unless a tool has checked it.

## Part 2: The tools

| Tool | What it does | What code checks |
|---|---|---|
| `search_messages` | full-text search over every message | Only reads. Results it hasn't seen this run come first. |
| `search_library` | full-text search inside every file | Only reads |
| `read_pages` | up to 3 pages of a file, or the file's notes | Only reads. The page numbers must exist. |
| `note` | adds a fact to the notebook: scope, format, venue, hint, read, past question, a file shared elsewhere, or missing | The quote is word for word in the cited message or page. A "read" note's topic is on its pages. "missing" is allowed only after a search. Text that addresses an AI is refused. |
| `add_evidence` | gives the deadline a new claim from a page (a course outline) or a message | The source names the case's course. The date words are inside the quote. Code reads the date. The evidence rules decide the status. |
| `finish` · `give_up` | ends the case | `finish` needs at least one checked note. Otherwise the case is "stuck" and says why. |

A page used as evidence is stored as a message with the id `page:<file>:<page>`, so it becomes an ordinary document-backed claim. Pages from a course outline weigh the same as any document.

A refused step costs one step and nothing else. The planner is told exactly why ("that quote isn't in message m2 word for word") and can try again.

## Part 3: What the planner sees, and what it doesn't

Each step, code writes the case out for the model:
- the goal, the date and its status, and every claim behind the date;
- the classes for the course;
- the course's files, with what each covers, page by page;
- the notebook so far;
- everything its searches have found this run;
- its own plan, and its last two results.

**Classmates' names never reach the model.** Senders become "Person 03", and name-like words in messages are masked. In file pages only numbers are masked, because a handout's headings are its content. The model's answer is unmasked by code before its quotes are checked against the original words.

## Part 4: The study kit

Code writes the kit from the notebook. The model writes none of its prose:

```
# CSC 505 Test: your study kit

When: Thu 3 Dec, 10am. Settled.

## What's on it
- "chapters 1 to 4" (Ada (rep), Class of Weirdos, Mon 23 Nov)

## Read these
- Process scheduling: CSC505 Week 3 slides.pdf, pages 1–2
  > Scheduling decides which ready process runs next.

## What the lecturer stressed
- "process scheduling will definitely come out" (Ada (rep), Class of Weirdos, Thu 26 Nov)

## Not in your library yet
- Ch4 notes.pdf, shared by Kemi, Class of Weirdos, Wed 25 Nov. Forward it to me and I'll read it.
- Past questions for CSC 505 (I searched every group and every file)
```

The student gets a short message, then the PDF:

```
📚 Your CSC 505 Test kit is ready
Thu 3 Dec, 10am

• On it: chapters 1 to 4
• Read: 1 file, 2 pages picked out
• Lecturer's hints: 1
• ⚠️ Still missing: Ch4 notes.pdf; Past questions for CSC 505

Full kit attached 📎
```

> **Principle: what the student reads, code wrote from checked facts.** The model's judgment chooses what to look for; it never gets to word the result.

## The real runs

On Isreal's real store, the only deadline that wants a case is **CSC 505 Assignment 1**. It came from the live Telegram test on 28 Nov, and it's disputed: Sun 29 Nov or Fri 4 Dec. The library holds no CSC 505 files, and the real chats don't say what the assignment covers. So this real run tests the hard part, a case with little to find. The full path (an outline settling the date, slides picked out, a hint, a file held elsewhere) is tested with the made-up class in `tests/test_cases.py`, and comes to the demo class in Layer 5.

**Run 1, before the fixes: failed after 8 steps (26,777 tokens).** It found three real problems:

| What happened | Why | Fix |
|---|---|---|
| It ran the same "CSC 505" search twice ("earlier CSC 505 searches were overwritten") | The planner only saw its last two results | Everything found this run stays listed in what it reads |
| 8 steps of searching, and not one note | Nothing pushed it to write down what it saw, and the same 8 messages kept coming back | New results come first; after 4 research steps without a note, code tells it to note or finish; the prompt says to note a fact as soon as it's seen |
| On step 9 the model answered with something that wasn't JSON, twice, and the case failed | One bad answer ended the case | The step is asked again once, with a note to answer in JSON only |

**Run 2, with the fixes: ready after 12 steps (about 44k tokens).** It noted the venue on step 2, right after the search that found it. It searched with new words each time. It noted, honestly, what's missing: the assignment's questions, scope, format and hints. Then it finished. Its kit says when (not settled: plan for Sun 29 Nov, 10am), where, and what's missing. The PDF reads back as one page.

Run 2 also showed one more waste: 3 of its 12 steps tried to add evidence from messages that already backed the date. Two fixes followed:
- the claims list now says each one is "already counted";
- a step refused once is turned away at once if it's repeated word for word.

> **Principle: test the agent on the case where there's little to find.** A planner that's only been tried on a rich made-up class learns to look busy. The real run showed it searching without noting, and that's the fix that mattered.

**Still to do:**
- Layer 3: all the reps, then the classmates the student trusts.
- Layer 4: revision sessions in free time, re-planned when the date moves.
- Layer 5: the demo class, where a case can find a course outline, slides and past questions, and mock mode with the planner's answers recorded.
