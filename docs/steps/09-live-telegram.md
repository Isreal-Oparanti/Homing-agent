# Step 9: Live on Telegram, and the bug only a live test could find

**What works now:**
- `homing run` reads the Telegram groups the bot is in, live:
  - each message is stored, screened, sorted (after 20 messages, or 10 quiet seconds) and checked;
  - deadlines are updated;
  - files posted in the group are downloaded into the library.
- **Alerts** go to the student at once only when a deadline due within 7 days is new, moved, disputed or cancelled, at most 5 a day. Everything else waits for the briefs (S8).
- **Only the student:** `tools/notify.py` refuses any other chat, the group included. Only the student's private `/start`, `/status` and `/stop` are obeyed.
- **Kill switch:** `/stop` cancels every task mid-step, writes `run_stopped`, then replies "Stopped." No run starts again until `homing stop --clear`.

**Tested for real (28 Nov), on @homing_agent_bot in a test group:**

| Time | What happened |
|---|---|
| 11:29 | "hellloo" in the group: stored, sorted as noise after 10 quiet seconds, no alert |
| 11:31 | `/start`: the greeting |
| 11:32 | "CSC 505 assignment 1 is due tomorrow by 10am": a deadline, an alert in 20 s ("new, and due soon") |
| 11:34 | "Dr Ade said in class today that the CSC 505 assignment 1 is now Friday": a change, a second alert |
| 11:35 | `/status` answered; `/stop` stopped it |

Nothing was posted in the group. 107 tests pass, including a full live run against a fake Telegram and a fake model.

---

## Part 1: Long polling, no framework

The bot asks Telegram for new updates and waits up to 50 seconds for an answer (`getUpdates`). It uses plain `httpx` rather than a bot library, for one reason: the kill switch cancels asyncio tasks, and a cancelled `httpx` request really stops. The last update seen is saved (`telegram_offset`), so a restart doesn't re-read old messages.

> **Principle: pick the plainest tool that lets you stop cleanly.**

## Part 2: The bug only the live test could find

The second alert said **"due Fri 04 Dec"**, settled. Our own rule says a claim of *less* work needs the rep, the official channel or a document behind it, and until then Homing should plan for the earlier date.

What happened: the first message came from a classmate with no source, weight 1. A rule meant to stop weak claims disputing strong ones ("only weight 2+ can dispute") also let that weak *earlier* date be ignored, so the later date won. That's backwards for a student: being early costs nothing, and being late costs marks.

The fix:
- when the heavier side means less work and nothing official backs it, **any** earlier date keeps it disputed;
- the planning date is the earliest date anyone gave.

The rep's word still beats a weak "isn't it Thursday?", because the rep is the backing. Rebuilt, the live test now reads: "CSC 505 assignment 1: Sun 29 Nov 10:00 or Fri 04 Dec, not settled yet." The case is a test now, so it stays fixed.

> **Principle: a rule written to stop noise can quietly break the rule it was meant to protect.** Test the safety principle itself, with the most awkward real input, not only the story it was written for.

## Part 3: What a judge can check

Every step of the live run is in the trace, in order:

`message_seen` → `model_call` → `sorting` → `tool_call` (add a claim) → `decision` → `tool_call` (send an alert) → `delivery` → `student_command` (/stop) → `run_stopped` → `delivery` ("Stopped.")

**Still to do:**
- Briefs (S8). `/brief` answers "coming soon" for now.
- Asking setup's questions on Telegram, rather than in the terminal.
- In a live group, a file takes its course from its name or caption. Using the sorter's course for it is a known gap.
