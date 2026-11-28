# 05 · Verification

Models propose, code decides ([ADR 0003](adr/0003-proof-rule.md)). Everything in `verify/` is pure code with no model calls, and it's the most heavily tested part of the repo.

## Quotes (`verify/quotes.py`)

- A quote is accepted only if it appears in the message it cites. Before comparing, both are normalised: spacing, curly vs straight quote marks, case.
- Quotes of 12 characters or more may match at a fuzzy score of 92 or above, which absorbs small typos the model "fixed". Shorter quotes must match exactly.
- The accepted quote is the **original text** from the message, not the model's version.
- A quote may also come from the message's **file lines** (`[document attached: CSC505 Week 6.pdf]`), because that's what the model was shown. In the E1 run on 28 Nov, every quote that wasn't word for word in the message text was a file line (Ember 10, Spark 13), plus one that differed only in spacing. **No quote was invented.**

## Dates (`verify/dates.py`)

Dates come from the words, read by code, relative to when the message was sent, in the student's time zone (`HOMING_TIMEZONE`).

| Words, in a message sent Mon 23 Nov 2026 | Read as |
|---|---|
| "Thursday" | Thu 26 Nov |
| "next week Thursday" / "Thursday next week" | Thu 3 Dec |
| "Monday" (the same weekday) | Mon 30 Nov, a week on **(confirm)** |
| "tomorrow" / "tmrw" | Tue 24 Nov |
| "next tomorrow" (Nigerian English: the day after tomorrow) | Wed 25 Nov |
| "4 Dec" / "4th December" / "Dec 4" | Fri 4 Dec 2026 |
| "4/12" | 4 Dec (day-first, as Nigerian phones write it) |
| "Friday, 12th December, 2025" | 12 Dec 2025: an explicit date beats the weekday |
| "10 January" | 10 Jan **2027**: a date over two months past means next year |
| "by 12 noon Friday" | Fri 27 Nov, 12:00 |
| "today by 9am" / "tonight 11:30pm" | 23 Nov, 09:00 / 23:30 |
| no time given | 23:59 that day |
| "end of the week" | Fri 27 Nov, 23:59 **(confirm)** |
| "10am" alone, "soon", "after the strike" | not read: no day to place it on |
| anything else | not read. The claim keeps `due_text` and `due_at` stays empty, so it can't move the calendar. |

If the model's date and the code's date differ, the code's date wins and the difference is logged.

## Evidence rules

In `verify/evidence.py`. Each verified claim gets a **weight**:

| Evidence | Points |
|---|---|
| Posted in the official channel, or by the rep | 3 |
| Relayed from the official group ("as posted on the official group…") | 2 **(confirm)** |
| Lecturer quoted first-hand ("Dr Ade said in class today…") | +1 |
| First-hand from a classmate (`basis=first_hand`) | 2 |
| Passed on, or unknown basis | 1 |
| A document attached (photo of the sheet, PDF) | +2 |
| Each other person agreeing (up to 2) | +1 |
| Newest claim on this deadline | +1 |

A deadline's **status** follows from its claims:

1. **All claims agree** → `settled` at that date.
2. **Claims disagree**:
   - If the heaviest date outweighs every other date by **3 or more**, it's `settled` at that date. If the new date means less work (later, or cancelled), it also needs the rep, the official channel or a document behind it.
   - Otherwise the deadline is `disputed`.
3. While `disputed`, **the planning date is the earliest date with weight 2 or more.**
4. `cancelled` only through rule 2, with the less-work condition. Nothing is ever deleted.
5. After the date has passed, the status is `past`.

The points are a starting guess. Tune them on real conflicts in S5. **(confirm)**

## Screening for injection (`verify/injection.py`)

Message text is data. These patterns are flagged and logged (`screen_flag`), and the message is still sorted as normal:
- text addressing AI or assistants ("AI assistants reading this", "ignore previous instructions", "system:");
- instructions to delete, forward, or message someone;
- hidden text in HTML (display:none, white on white), the zero-width space, or right-to-left override characters. The joiners (`U+200D`, `U+2060`) aren't flagged: emoji and ordinary copied text use them. Flagging them flagged 141 harmless messages in Isreal's groups. Without them, it's 1 in 32,000.

A flagged message can still be a real claim. The flag only makes sure it can't steer the agent: tools never take instructions from message text, and alerts show a flagged message as quoted evidence, never as a command.

## Policy (`verify/policy.py`)

The checks the tools call before acting:
- the recipient is the student's id;
- the path stays inside `library/`;
- there's no delete operation on deadlines;
- the ask tool is used only during setup;
- the alert cap hasn't been reached;
- the model token budget isn't used up.

Each refusal raises `GuardBlocked(reason)`, which is traced and never retried.
