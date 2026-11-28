# Step 12: A review pass before going further

On Saturday 28 Nov, after S9, Isreal asked for a pass over everything built so far: issues that would bite us later, and technical debt. This is what it found and what changed. 125 tests pass, and the Trap Pack was run again (run 4).

## Things that could crash or lose work

| Found | Fixed |
|---|---|
| A failed Telegram send raised an error that escaped the pipeline and **stopped the whole agent**. Briefs had the same problem. | `Notifier.send` retries once, traces `delivery_failed`, and returns. The run carries on. |
| A batch the model failed on (after the gateway's own 4 tries) was **lost**: its 20 messages were never sorted, even once the model recovered. | Failed batches are kept and retried: every minute live, at the end of a replay, up to 3 rounds. |

> **Principle: a failure in one step must not stop the agent or quietly lose work.** Retry what can be retried, and log what can't.

## A secret that could have leaked

A failed Telegram file download raised `httpx`'s own error, whose message contains the request URL, and **the URL contains the bot token**. That message went into the trace. A committed trace with a token in it disqualifies the entry.

Two layers now:
1. the Telegram client never puts its URL in an error;
2. every trace line goes through `redact_secrets`, which blanks anything shaped like a bot token, an `sk-` key, a Meta `LLM_` key, a GitHub or AWS key, or a bearer header.

> **Principle: defend secrets in depth.** Fix the leak, then add a net for the next one you haven't found.

## Things that would quietly be wrong

| Found | Fixed |
|---|---|
| A demo replay on the real store would record its simulated briefs as sent, so **the student's real briefs on those dates would be skipped**. | Replays keep "sent" in memory only (`persist=False`). |
| An email's hidden HTML text wasn't checked when the email also had a plain-text part (Trap 01). | The HTML part is always checked. Run 4 flags Trap 01. |
| No size limit on drop-folder files. | Over 20 MB, a file is noted, not read. |
| Telegram files were stored twice: the downloaded copy plus the library's copy. | The downloaded copy is deleted after filing. |
| A failed model call was always recorded as having used every attempt. | It records the attempts it really used. |

## Technical debt paid down

- **`cli.py` was 489 lines**, over the 400 rule, and reached into the store's private connection. Now:
  - `cli.py` only parses arguments;
  - `commands/inputs.py` and `commands/agent.py` do the work;
  - the store has `message_outcome()` and `delivery_texts()`.
- **The commands had no tests.** `tests/test_cli.py` now runs stats, replay, library, setup, deadlines and the kill switch end to end, plus the drop report and the canary check.
- **A brief test depended on real timing** (sleep 1.4 s, hope the clock got there), so it could fail on a slow machine. It now runs at speed 0 and stops after two briefs, so it gives the same result every time.
- **Indexes** on claims, deadlines, deliveries and materials (migration 3).
- **`setup --set`** printed the old guesses after saving a correction. It now prints what was saved.
- **The docs** caught up with the code: the commands, the data model and its migrations, the trace events, the failure handling, the redaction and the folder layout.

## Left as known limits

- `run_replay` and `run_live` still set up the store, trace and gateway separately. Merging them is a refactor for after the hackathon.
- In a replay, groups are sorted in batches, so claims from different groups can be weighed slightly out of time order. `homing deadlines --rebuild` replays them in exact time order.
- Profile reps are display names per source: the rep's Telegram name has to be added for live use.
