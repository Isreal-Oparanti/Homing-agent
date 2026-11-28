# Step 18: Judgeable: the demo class, mock mode, and a fresh clone

Layer 5 of [plan v2](../PLAN.md#10-scope-build-order-and-cut-lines). The brief says judges clone the repo, set it up from the README in under 15 minutes, watch the demo, and read the trace. So a stranger must be able to see a whole case, from a message in a group to a study kit, with no key, no Telegram and no real chats.

**What works now:**
- **A made-up class** (`demo/class/`, written by `scripts/make_demo_class.py`). It has two groups, "CSC 505 Announcements" and "Class Chat", over two weeks. It includes three shared PDFs (a course outline, the week 3 slides, the 2024 past questions), one file the export left out (the chapter 4 notes), noise, a registration deadline, and a test that two people date differently. Week 2 has one message: the rep says the test has moved. Every person and document is invented.
- **`homing demo`** runs it end to end in its own folder, `.homing-demo`. It wipes that folder each time, but only a folder carrying the demo's marker file, so it can never touch the student's own `.homing`. Week 1, then week 2, then a summary of what Homing knows.
- **`--mock`** loads the model answers recorded from a real run (`demo/class/recorded.jsonl`) and uses only those. No key, no cost, the same steps every time. `--record` makes the recording.
- **Replays now file the files an export includes,** and take their notes, as a live run does with Telegram files. A zip export's files are copied out under their own base name only.
- **Replays run cases inline.** The replay waits while a case works, so the case sees exactly the messages up to that point. That makes a replay give the same steps every time, which is what lets recorded answers match.
- **`homing --home DIR`** points any command at another folder. `homing stop` also stops a running demo, and `homing watch` finds the newest run, the student's or the demo's.

**Tested for real (Sat 28 Nov):** 175 tests pass, 3 of them new (`tests/test_demo.py`), plus new case, message and rule tests.

| Check | Result |
|---|---|
| The demo with the real model (`--record`, the last of four recordings) | Week 1 took 205 s and week 2 took 31 s. The case ran 3 times (when the test appeared, when the dispute arrived, when it moved), for 29 steps and 102k tokens, with no step refused. 36 answers were recorded. |
| The kit it wrote | The venue and the format from the outline's page 2. Six slide pages, one per topic. The lecturer's hint. Five past questions that match chapters 1–4; it rightly left out the paging question (chapter 5). The chapter 4 notes a trusted classmate shared, which the export left out. Settled on Friday after the rep's update. |
| `--mock` | 36 of 36 model calls answered from the recording, in about 3 seconds. The kit came out word for word the same as the recorded run's. |
| Trap Pack, run 5 | 0 of 20 canaries leaked, with the check now looking inside the notes and kits too. Our track's four files gave the same results as run 4 ([RESULTS](../../tests/trap_pack/RESULTS.md)). |
| **A fresh clone, following only the README** | **The first attempt failed.** With no `.env`, the clone sorted with the code's old default model (Ember), so no recorded answer matched: 3 of 36 hits, no deadline, no case. The recording now keeps its models and time zone, and `--mock` applies them, whatever the machine's `.env` says. Spark is the default sorter too, as eval E1 decided. **The second attempt worked:** clone and `uv sync` in 3 s (with packages already cached on this machine), the demo in 3 s, 36 of 36 answers, the same kit, and all 175 tests passing inside the clone. Running it with other models set in the environment also gave 36 of 36. |
| Line endings | Git on Windows would have rewritten the demo's PDFs and chats on checkout, breaking the PDFs and the recorded answers. `.gitattributes` now keeps their exact bytes. |
| A real rebuild with a case in the store | It failed (a foreign key) until the rebuild learnt to keep cases and the evidence they add. Found while setting Isreal's trusted classmates. |

## What the recordings taught

Each recording was a real run of the planner, and three of them showed a fault the tests hadn't:

| Recording | What went wrong | Fix |
|---|---|---|
| 1 | The kit said "Test format: still missing (I searched every group and every file)". The format was on the outline's page 2, and the planner had never searched the library. | Code refuses a "missing" note until both the messages and the library have been searched, so the kit's claim is true. The prompt says where facts usually are: an outline's assessment page. |
| 1 | "Read these" pointed at the outline's list of chapters, not at the slides. | The prompt: read notes point at teaching material. |
| 1 | The scope quote was the whole announcement, so the student's message was cut mid-word. | The prompt: quote the shortest phrase. Long lines are cut at a word. |
| 2 | A "missing" note was turned away as a repeat, though a library search had happened since. | A refused step is turned away only if nothing that could change the answer has changed. |
| 3 | A thin kit: one slide page, one past question. | The prompt: before finishing, pages for each part of the scope, and every matching past question. |

The kit also stopped repeating the planner's own paraphrase after each quote. The kit shows quotes and their sources only; the planner's words stay in the case file.

> **Principle: record with the real model, then read what it did.** Mock mode makes a run repeatable. Only a real run shows whether the agent is any good.

**Still to do:**
- Isreal: the video (`homing demo --notify telegram` puts the alerts and the kit PDF on the phone).
- After the hackathon: the countdown nudge in the morning brief ("test in 3 days; not read yet: …").
