# Step 8: Setup that works itself out, and asks once

**What works now:** `homing setup --timetable SCREENSHOTS` reads the stored chats and the timetable, then works out:
- the student's courses (from the timetable);
- the official voice (an announcements group);
- the class rep.

It prints one message: what it found, then numbered questions about only what it isn't sure of. `--set` corrects a guess. `--finish` locks setup, so Homing never asks again, and rebuilds the deadlines with the rep and courses known.

**Tested for real (28 Nov), on Isreal's four groups and Classboard screenshots:**

| Guess | Result | Sure? |
|---|---|---|
| Timetable | 5 classes: CSC 505 Mon, CSC 515 Tue, TPD 501 Wed and Fri, CPE 517 Thu, with times and venues | yes |
| Courses | CPE 517, CSC 505, CSC 515, TPD 501 | yes |
| Official voice | the announcements group: one person wrote 75% of its 65 posts in a year | yes |
| Rep | that same person: score 154, next best 11 | yes |
| Other course codes | AEE 202, CSC 315, SEA 001, SEO 002, SEO 003, mentioned a lot recently | **asked** |

So the one question is: "Are you taking any of these?" 100 tests pass.

**Answered and finished (28 Nov):** Isreal said "None of them, those are last session's courses". `homing setup --set courses_maybe= --finish` cleared them, locked setup, and rebuilt the deadlines. The rep's claims now weigh 3 as official. Only 1 of the 27 claims in the last 45 days was the rep's, because the rep mostly posts in the announcements group, which was quiet.

---

## Part 1: Count first, ask only about what's unclear

Nothing here asks the model who the rep is. Code counts who posts where, and how often their messages turn out to be deadlines, changes, class updates or notes. The model only reads the timetable picture, which code then cleans up: real weekdays, HH:MM times, normalised course codes, no class listed twice.

> **Principle: plug and play means the agent does the work and the student only settles what's genuinely ambiguous.** Here that's one question, not a form.

## Part 2: The first rule failed on real data

The first version looked only at the last 120 days. In that time, the announcements group had exactly **one** post, so it wasn't recognised. With no official group, the rep guess fell back to "most useful messages", which was a near-tie (11 against 10), so setup had to ask.

Looking at a year changed everything. One person wrote **75%** of the announcements group, while in the chat groups even the top three together wrote 24–48%. The rule is now "one person writes 60% or more of at least 10 posts over the past year". With the official group found, the rep is obvious: 154 against 11.

> **Principle: choose the window to fit how often the thing happens.** Announcements are rare, so judge them over a year. Course mentions are frequent, so 120 days is enough.

## Part 3: Asking is a tool with a limit

The questions go to the student once. `--finish` sets `setup_finished`, and from then on `require_setup_open` refuses any further question. The same guard will protect the Telegram ask in S7.

**Still to do:** deliver the one message, and read the answers, on Telegram (S7).
