# Step 14: Messages a student actually wants to read

Isreal's verdict on the first alerts: "not well formatted at all". They were a wall of text, with "weight 4" in it. Homing's whole value reaches the student through these messages, so they now follow one style (`agent/messages.py`), sent in Telegram's HTML mode.

## The style

1. **A one-line headline with one emoji**, saying what this is: 📌 new, ⚠️ disputed, 🔄 moved, ✅ settled, ❌ cancelled, ☀️ morning, ⏰ before class, 🗓️ week ahead.
2. **The facts, with dates and what to do in bold.** Times read like a person says them: "Sun 29 Nov, 10am (tomorrow)", "12 noon".
3. **Evidence as a quote block**, with who said it underneath: "— Ada (rep), Class of Weirdos".
4. **One closing line:** what Homing did ("On your calendar ✅") or will do ("I'll message you the moment it's settled"). _Replaced on 29 Nov by [step 21](21-messages-for-a-busy-student.md): "On your calendar" wasn't true for the student's phone._
5. **No weights or jargon.** "was there", "passing it on" and "no source given" replace `first_hand`, `passed_on` and `unknown`. The weights stay in the trace and in `homing deadlines --evidence`, for judges and debugging.

Before and after, for the disputed deadline from the live test:

```
Before:
CSC 505 assignment 1: due Fri 04 Dec.
- Sun 29 Nov 10:00: JSON, Sat 11:32, source unclear: "…" (weight 1)
- Fri 04 Dec: JSON, Sat 11:34, heard it first-hand: "…" (weight 4)
(Why now: date changed.)

After:
⚠️ CSC 505 Assignment 1: two dates going round

• Sun 29 Nov, 10am: JSON, no source given
• Fri 4 Dec: JSON, was there

👉 Plan for Sun 29 Nov, 10am (tomorrow) for now. Early costs you nothing; late costs marks.

I'll message you the moment it's settled.
```

## How it's built

- **Code writes every message** from the database, so dates, quotes and names are real. No model writes these messages, so none can be made up.
- **Everything dynamic is HTML-escaped,** because a classmate's message can contain `<` or `&`.
- **If Telegram ever rejects the formatting,** the retry goes as plain text, so the student still gets the message.
- **The terminal** (`ConsoleNotifier`, for judges without Telegram) prints `to_plain()`: the same message with tags removed and quotes indented.
- **Where several people give the same date,** the message shows whoever said it first, the source, and counts the rest ("1 other agrees").

> **Principle: the product is the message.** Everything upstream (sorting, checking, weighing) only matters if the student can read the result in five seconds and know what to do.
