# traces

Every run writes a log here: what the agent saw, what it decided and why, which tools it called, and what came back. The committed traces come from runs on a made-up class, never from real chats.

They're the demo's three weeks, as `homing demo --mock` replays them (30 Nov). Every model answer in them was recorded from a real run with `muse-spark-1.3` (`demo/class/recorded.jsonl`). Read one with `uv run homing watch traces/demo-week1.jsonl --once`.

| File | What it is |
|---|---|
| `demo-week1.jsonl` | Week 1, 19 messages. Three PDFs are read and noted. The test and a registration deadline are found. Two dates go round for the test, the evidence is weighed, and Homing plans for the earlier one. The CSC 505 case plans, searches, reads pages and writes the kit, then runs again when the dispute starts. |
| `demo-week2.jsonl` | Week 2. The rep passes on the lecturer's change: the test is settled on Friday, and the kit runs again. A classmate says tomorrow's class has moved, and the rep confirms it. |
| `demo-week3.jsonl` | Week 3. The rep sets CPE 517 Assignment 2, and its kit finds no question yet (STUCK). A photo arrives with no caption. The model reads its words, code links it to the assignment (NEW INFO), and the kit runs again with it. A lone "I heard the test is cancelled" is weighed and leaves Friday standing. |
| `demo-kit.md` | The CSC 505 Test kit: what the student gets, also as a PDF |
| `demo-kit-cpe517.md` | The CPE 517 Assignment 2 kit, built from the photo's words, which are marked "read from the photo" |

The Trap Pack runs' traces are in [`tests/trap_pack/traces/`](../tests/trap_pack/traces/).
