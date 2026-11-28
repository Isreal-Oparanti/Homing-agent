# Step 10: Briefs at the moment they matter

**What works now:**
- **Three briefs**, built by code from what Homing holds:
  - **morning, 07:00:** today's classes, what's due in the next 7 days, new files since yesterday;
  - **before class, an hour ahead:** the class and venue, what's due for that course, its latest notes;
  - **Friday, 18:00:** next week's timetable, and everything due before the next weekend.
- **The scheduler** sends each one at its time on the agent's clock, and `/brief` on Telegram sends the morning brief now.
- **Replays can talk:** `homing replay … --speed 3600 --notify console` shows alerts and briefs in the terminal (no Telegram needed, for judges), and `--notify telegram` sends them to the student. `--linger-hours` keeps the clock running after the last message, so a later brief still goes out.

**Tested for real (28 Nov), on Isreal's data:**
- **Monday's morning brief:** "Classes today: CSC 505 10:00-12:00 at HSLT B".
- **The Friday brief:** the whole week (CSC 505 Mon, CSC 515 Tue, TPD 501 Wed and Fri, CPE 517 Thu), with the live test's deadline marked "not settled yet: plan for this date".
- **On a fast clock** (ten simulated hours a second), the Monday morning brief and the before-CSC 505 brief went out in order.
- **113 tests.**

---

## Part 1: The timetable is the clock

The plan's idea, from Homing's start, is to bring the right thing back **at the moment it's needed**. For a student, those moments are on the timetable: the morning, the hour before each class, the end of the week. So `upcoming()` turns the timetable into a list of moments, and the scheduler sleeps until the next one.

> **Principle: time things to the user's real schedule, not to when data happens to arrive.**

## Part 2: Code writes the briefs

No model writes a brief. Each line comes from the database: classes from the timetable, deadlines from the evidence rules (disputed ones say "not settled yet: plan for this date"), files from the library. That keeps briefs fast, free and impossible to hallucinate.

> **Principle: if a template can say it, a template should.** Use the model where judgment is needed, and nowhere else.

## Part 3: Late is worse than never, for a brief

If the clock jumps past a brief's time (a replay skipping a quiet weekend, or the laptop asleep), a brief more than an hour late is skipped and traced as `brief_skipped`, not sent. A "your class is in an hour" message arriving after the class is worse than silence.

## Part 4: The library now uses the agent's clock

A test caught this. The library stamped files with the wall-clock time, so in a replay a file "posted" on Sunday looked as if it arrived today, and the morning brief's "new since yesterday" was wrong. The library now takes the agent's clock, like everything else.

> **Principle (again): nothing reads the wall clock directly.** See [step 3](03-foundations.md).
