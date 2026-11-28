# Step 5: Code checks every label, and masking that actually covers people

**What works now:**
- `homing replay EXPORTS --sort-days 7` stores everything, then sorts the last 7 days with the model in batches of 20 per group. Every label is checked by code before it's saved.
- **Checks** (`verify/`):
  - the quote must be in the message, or in its file line. A long quote can match fuzzily at 92% or more, and what's saved is always the original words;
  - the due words must be in the message, and code turns them into a date;
  - the course must be named in the message, or already known;
  - a message the model skipped is dropped, not guessed.
- **Screen:** messages that address an agent, try to override instructions, or hide text are flagged and logged.
- **Policy guards** for the tools that come next: one recipient, writes only inside the library, no questions after setup, an alert cap.
- **Masking** now also hides names written inside messages and matric numbers, not just senders and phone numbers.

**Tested for real (28 Nov):**
- **The last 7 days of all four groups** (21–28 Nov, 395 messages), sorted by Spark in 341 s:
  - 354 noise;
  - 22 details;
  - 16 class updates;
  - 1 deadline;
  - 1 set of notes.

  One label was dropped because its quote wasn't in the message. So few deadlines fits a semester whose lecturers are only just starting.
- **77 tests**, including the full date table and a pipeline run against a fake model.

---

## Part 1: The model proposes, code disposes

A label goes in the database with `verified` set only when code has checked it. The checks are strict where being wrong is costly, and lenient where it isn't:

| If… | Then |
|---|---|
| the quote isn't in the message | the label is **dropped**. A claim with no evidence isn't a claim. |
| the due words aren't in the message, or can't be read | the label is **kept**, but with **no date**. It can't move the calendar. |
| the course isn't named and isn't known | the label is kept **without a course** |

> **Principle: fail closed on evidence, fail soft on detail.** Losing a date is safer than inventing one. Losing a whole label because its course was implied would throw away real information.

## Part 2: Dates are read from the words, by rules you can test

"next week Thursday", "Thursday next week", "next tomorrow" (Nigerian English for the day after tomorrow) and "Friday, 12th December, 2025" all have a row in the golden table ([05](../05-verification.md#dates-verifydatespy)), and a test for each.

While writing the table, I found I'd assumed 24 Nov 2026 was a Monday. It's a Tuesday. The tests caught it.

> **Principle: write the expected answers down before trusting the code, including the dates in your own docs.**

## Part 3: A screen that cries wolf gets ignored

The first real run flagged **141** messages as tricks. Almost all were innocent:
- combined emoji such as 🤷🏽‍♂️ contain an invisible joiner character;
- 47 messages of copied text contain a "word joiner".

After dropping those two characters from the check, **1** message in 32,000 is flagged.

> **Principle: test a safety check on real data before trusting it.** A flag on every emoji teaches everyone, people and code, to ignore flags.

## Part 4: Masking that covers the people in the text

E1 showed that names inside messages (a list of students) and matric numbers reached the model. Now:
- runs of two or more capitalised name-like words become `[name 1]`;
- `MEE/2021/007` becomes `[id 1]`.

Course words ("Computer Science") and lecturers after Dr or Prof are kept, because they're needed to judge the message. Everything is replaced **by position**, so the original spacing comes back exactly. The quote check depends on that.
