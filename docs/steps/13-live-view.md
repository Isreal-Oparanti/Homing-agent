# Step 13: The live view

**What works now:** `homing watch` in a second terminal follows the newest run's trace as it's written. You can also give it a trace file, `--all` to see every message, and `--once` to print and stop. Each step gets one line, and every 5 seconds a tally line shows:
- messages;
- labels by kind, and dropped labels;
- flagged messages;
- decisions and tool calls;
- what was sent and what failed to send;
- what the guards blocked;
- model calls, tokens and model time.

It stops by itself when the run ends.

**Tested for real (28 Nov), on the live Telegram run from that morning:**

```
10:33:03  LABEL      deadline · CSC 505 · due Sun 29 Nov 10:00
10:33:03  TOOL       add a claim to CSC 505 assignment 1  [deadlines.add_claim]
10:33:03  DECIDE     CSC 505 assignment 1: settled, plan for Sun 29 Nov 10:00
                    why: Every claim with real weight agrees.
10:33:04  TOOL       send a alert  [notify.send]
10:33:06  SENT       alert sent to the student
...
10:35:14  STOPPED    /stop from the student on Telegram
[stopped] messages 3 | labels: noise 1, deadline 1, change 1 | … | sent 5 | blocked 0 | model calls 3, tokens 4,266 …
```

That trace still shows the rule bug the live test found ("1 weaker claim noted but not enough to dispute it"), because it was recorded before the fix. A trace is history, and it stays honest. 129 tests pass.

---

## Part 1: The view reads the trace, nothing else

The live view has no hook into the running agent. It reads the same JSONL file the judges read, and tallies it. So it can't show something the trace doesn't record, and if it looks wrong, the trace is wrong too.

> **Principle: one source of truth for what the agent did.** The view, the judges and the replay all read the trace.

## Part 2: Reading a file that's still being written

The agent writes a line at a time, and the view may read halfway through one. `read_new_lines` takes only complete lines (those ending in a newline), and remembers the byte offset, so the half line is picked up on the next pass. A test writes half a line, reads, finishes the line, and reads again.

## Part 3: Show steps, count the flood

A replay can see thousands of messages, so `message_seen` events are counted, not printed, unless `--all` is on. Everything that is a decision or an action gets its own line: labels, decisions (with **why**), tool calls, deliveries, refusals, retries, commands and the kill switch.

> **Principle: a live view is for following the agent's reasoning, not for scrolling raw data.**
