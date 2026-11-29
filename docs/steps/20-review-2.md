# Step 20: A second review pass, over everything since the first

On Sunday 29 Nov Isreal asked for the same audit as [step 12](12-review.md), done the same way: go over everything built since, and fix what would bite us later and any technical debt. That covers the live view, the messages, reading (layer 1), cases (layer 2), people (layer 3), the demo (layer 5) and class updates. Same four headings as last time. Two commits: part 1 for reliability and correctness, part 2 for the debt.

After the fixes: **192 tests pass**, and the Trap Pack was run again (**run 6: 0 of 20 canaries leaked**). Our track's four traps came out the same as in runs 4 and 5.

## Things that could crash or lose work

| Found | Fixed |
|---|---|
| In a live run, a file that broke the notes step **ended the notes task, which stopped the whole agent**. It's the same pattern step 12 fixed for sending. | Each file's notes are tried on their own: a failure is logged as `tool_error`, and the agent carries on. |
| Files read but never noted, and cases left open or cut off mid-run, were **never picked up again** after a restart. | A live start queues the newest un-noted files, and every unfinished case whose deadline still needs one. A case cut off mid-run is marked as such and runs again. |
| A planner step with odd arguments could raise inside a tool and **end the case**. | A tool that fails costs that one step, and the planner is told why. |
| A broken file inside a zipped export **stopped the replay**. | It's logged as `file_failed`, and the replay carries on. |

> **Principle (from step 12, still true): a failure in one step must not stop the agent or quietly lose work.** Every background task now follows it, and so does everything queued in memory.

## A secret or a name that could leak

Nothing new found. Each new path was checked:
- **Sending the kit:** a failed `sendDocument` reports only the error type, never the URL with the bot token.
- **Traces:** every line still goes through the secret-redactor.
- **The planner:** it sees classmates as "Person 03". Files keep their headings but not their numbers.
- **What's committed:** the recordings and traces hold the made-up class only, and the scan checks every commit for the real names.

## Things that would quietly be wrong

| Found | Fixed |
|---|---|
| The before-class brief showed class updates from the last 6 days, so **last week's "no class today" could appear before this week's class**. | Only updates since that course's previous session ended count, in briefs and in an alert's "said before". |
| The morning brief listed today's classes at their **timetable venue, even when an update had moved one**. | The update shows under the class it changes. |
| Five classmates repeating one rumour meant **five alerts**. | One alert per rumour. A rep's word always alerts. |
| A case that ran again and found nothing new **sent the same kit again**. | A kit that hasn't changed isn't resent. The trace says so. |
| A cancelled or past test's case **ran again** (tokens spent), and its kit said "plan for this date". | The case closes instead. An undated kit says there's no date yet. |
| Running out of tokens told the student to **clear the kill switch**, which wasn't on. | It says the run used its token budget, and how to start again. |

## Technical debt paid down

- **Three files were over the 400-line rule.**
  - `store/repo.py` (707) is now `Store` made of topic parts: `deadlines.py`, `library.py`, `cases.py` and `models.py`, with shared helpers in `common.py`. Each method moved by its exact source lines, and a check confirmed none was lost.
  - `agent/cases.py` (465) lost the desk to `agent/case_desk.py`.
  - `agent/loop.py` (450) lost the replay runner to `agent/replay_run.py`.
  - Every file is now under 400 lines.
- **`homing demo` reached into the store's private connection.** The store now has `cache_entries()`.
- **Unused imports** left by the moves were removed (a small checker found them).
- **The new commands had no tests.** `tests/test_cli_layers.py` runs `library add/read/show`, `search`, `case list/show/run`, the global `--home`, and **the whole mock demo** from an empty folder with no `.env`. So if the recorded answers ever stop matching, a test fails.
- `docs/09-dev-workflow.md` and `AGENT.md` list the new modules.

192 tests pass. That includes 7 for part 1's fixes (`tests/test_review_2.py`) and 4 for the new commands (`tests/test_cli_layers.py`).
