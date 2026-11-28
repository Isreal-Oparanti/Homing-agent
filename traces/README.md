# traces

Every run writes a log here: what the agent saw, what it decided and why, which tools it called, and what came back. The committed traces come from runs on a made-up class, never from real chats.

| File | What it is |
|---|---|
| `demo-week1.jsonl` | Week 1 of the demo class, with the real model (`muse-spark-1.3`). It covers 19 messages sorted, three PDFs read and noted, the test and a registration deadline found, the dispute weighed, and the CSC 505 case planned and run twice. |
| `demo-week2.jsonl` | Week 2. The rep says the test has moved, the date is settled on Friday, and the case runs again and updates the kit. |
| `demo-kit.md` | The study kit that run wrote: what the student gets, also as a PDF. |

Read one with `uv run homing watch traces/demo-week1.jsonl --once`. The Trap Pack runs' traces are in [`tests/trap_pack/traces/`](../tests/trap_pack/traces/).
