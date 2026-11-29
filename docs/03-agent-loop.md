# 03 · The agent loop

The loop is ordinary code. The model is called at four points, each with one job, and code checks every answer before anything acts on it.

| Step | Who | Module |
|---|---|---|
| Store and dedupe | code | `store/` |
| Screen | code | `verify/injection.py` |
| Sort | model (`MODEL_SORT`) | `agent/sort.py` |
| Check the sorting | code | `verify/quotes.py`, `verify/dates.py` |
| Act | tools | `tools/library.py`, `tools/calendar.py`, `tools/notify.py` |
| Weigh claims | code, with the model wording the reason | `verify/evidence.py`, `agent/judge.py` |
| Decide whether to alert | code | `agent/alerts.py` |
| Brief | code builds, model words, code checks | `agent/briefs.py` |
| Setup | code counts, model proposes, code checks | `agent/setup.py` |

## Sorting

- Messages are sorted in **batches** of up to 20, or whatever arrived in the last 10 seconds, so thousands of messages don't mean thousands of calls. **(confirm the batch size in S2)**
- Each message goes in as a numbered block, with masked senders (`Person 07`, and `(rep)` when the profile says so) and its time.
- The answer is JSON, validated against a schema. For each message: `kind`, `course`, `quote` (exact words), and for deadlines and changes `item`, `due_text`, `basis` and `direction`.
- **Code then checks:**
  - the quote appears in that message;
  - `due_text` appears in the quote and parses to a date;
  - the course is known, or is a course code that appears in the text.

  A sorting that fails a check is **dropped and logged**, never guessed.

## Deadlines

1. Each checked deadline or change message becomes a **claim**.
2. Code works out which deadline it's about (`agent/deadlines.py`): the course plus the kind of work and its number, found in the words ("assignment 2", "test", "siwes report"). A reply with no course ("he said Friday for assignment 2") joins the same kind of work discussed in the same group in the last 14 days. A claim with neither a course nor a kind of work is logged as `claim_unmatched` and not used.
3. `verify/evidence.py` recomputes the deadline's status from all its claims, using the [evidence rules](05-verification.md#evidence-rules).
4. If the status or the planning date changed, `tools/calendar.py` rewrites `calendar.ics`, and `agent/alerts.py` decides whether to alert.
5. When a deadline becomes disputed, `agent/judge.py` writes the explanation from a **code template**, with every date and quote straight from the database. (A model-written version is possible later, but code would have to check its quotes and dates.)
6. `homing deadlines --rebuild` recomputes every deadline from the checked labels. The deadlines are derived data, so a rule change can be applied to everything already seen.

## Alerts

An alert goes out at once only when:
- a new deadline is due within 7 days;
- a settled deadline's date changed;
- a deadline due within 7 days became disputed;
- a date only classmates had given, due within 7 days, is now said by a rep or the official group ("✅ Confirmed").

Every "New" or "moved" alert says who stands behind the date: the rep or the official group ("so it's confirmed"), a document, or neither ("likely, not confirmed"). See [step 19](steps/19-class-updates.md#deadlines-say-who-backs-them-too-isreals-live-test-29-nov), and [step 21](steps/21-messages-for-a-busy-student.md) for the wording.

Everything else waits for the next brief. Alerts stop at 30 a day, as a guard against a runaway loop, and the student is told once when that happens. Repeats are dropped before an alert is made, so every alert is news.

**When something fails** (review, 28 Nov):
- **A send that fails** is retried once, then traced as `delivery_failed`, and the run carries on.
- **A batch the model fails on** is kept and retried: every minute in a live run, at the end of a replay, up to 3 times, before its messages are left unsorted and logged.

## Tools and their limits

| Tool | Can | Refuses (in code) |
|---|---|---|
| `library.file(material)` | Copy a file into `library/<COURSE>/`, record it, and replace an older version | Paths outside `library/`; files over 50 MB; executables |
| `calendar.write()` | Rewrite `calendar.ics` from the `deadlines` table | — (it only reads the table) |
| `deadlines.add_claim(claim)` | Add a claim and recompute the status | Deleting a deadline; changing a status without the evidence rules |
| `notify.send(text)` | Send to `HOMING_STUDENT_TELEGRAM_ID` | Any other chat id, including groups |
| `notify.ask(questions)` | Ask during setup | Any call after setup has finished |

Every tool call writes `tool_call` and `tool_result` trace events. Every refusal writes `guard_blocked`.

## Setup

`agent/setup.py`, run by `homing setup [--timetable IMG…] [--set KEY=VALUE] [--finish]`. **Code counts and decides. The model only reads the timetable screenshot.**

1. **Courses:** the timetable's courses are sure. Other course codes mentioned at least 5 times in the last 120 days become the one question: "Are you taking any of these?"
2. **The official channel:**
   - a group whose name says official, announcement or notice;
   - or one where three or fewer people post;
   - or one where **one person writes 60% or more of at least 10 posts over the past year**.

   It uses a year because announcements are rare: in a quiet 120 days, Isreal's announcements group had a single post. Over the year, one person wrote 75% of its 65 posts. In the chat groups, even the top three together wrote 24–48%.
3. **The reps** (classes have more than one): each post in the official channel over the year scores 3, and each useful message (deadline, change, class update, notes) in the last 120 days scores 1. The top scorer is the first rep. Anyone else with at least 3 posts and 5% of the official channel's posts is a likely rep too. It's **sure** only when one person stands out (at least twice the next) and nobody else posts there regularly; otherwise the student is asked once to confirm the list. In Isreal's data one person wrote 49 of the 65 real official posts (154 against 11). Nobody else wrote more than 2, so a second rep has to be added by the student. Every rep's posts count as official wherever they're posted. Names match as whole words or, for numbers, on the last 10 digits (`verify/people.py`).
   - **Trusted classmates** are the student's own choice: setup asks once, optionally, and `--set trusted=NAME,NAME` saves them. Their claims get +1 weight, never a rep's standing.
   - `homing setup --people` re-checks the reps any time: it suggests, never overwrites. It also lists who posts the most deadlines and changes, where a rep who never posts in the announcements group, or someone the student trusts, can be spotted.
4. **When the official group can't be read** (chat privacy on), its news still arrives through the groups that allow it: the official channel above, the rep's posts, and relayed messages that say they come from it ("as posted on the official group", 50 such messages in Isreal's data). A relayed official message gets its own weight in the [evidence rules](05-verification.md#evidence-rules).
5. The timetable comes from a screenshot of the student's own Classboard timetable (the model reads the image), or, if that fails, the student types it once. It's always shown to the student to confirm. Classboard is never scraped.
6. **The one check:** a single message saying what it worked out, followed by numbered questions about only the unsure things. In the terminal now; on Telegram from S7. Corrections come back as `--set reps=…`, `courses=…`, `official_channels=…`.
7. **`--finish`** sets `setup_finished`. After that the ask tool refuses (`require_setup_open`), and the deadlines are rebuilt with the rep and courses known.
