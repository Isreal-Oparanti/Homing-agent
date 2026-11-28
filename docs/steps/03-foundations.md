# Step 3: Foundations: the store, the trace, the gateway, the clock and the kill switch

**What works now:**
- `homing replay EXPORTS…` merges exports into one timeline and feeds them, in time order, through the pipeline. For now the pipeline stores each message once and traces it.
- `homing stop` turns the kill switch on: a running replay stops within half a second and writes `run_stopped`. New runs refuse to start until `homing stop --clear`.
- Every run writes a trace, `.homing/traces/<run-id>.jsonl`, one line per step.
- The model gateway is ready for slice S2. It masks names and numbers, caches answers, enforces a token budget, retries what's worth retrying, checks the JSON against the schema, and records every call.

**Tested for real:**
- The three real class exports (10,371 messages, counting system lines) were stored in 5.4 s.
- Replaying them again stored nothing new.
- The trace has 10,373 lines: one start, one per message, one finish.
- 39 tests pass in about 2 seconds, with no network and no key.

---

## Part 1: One timeline, on the agent's own clock

Nothing in Homing calls `datetime.now()`. It asks the **clock**. A live run uses the real clock. A replay uses a **fast clock** that starts just before the first message and runs at whatever speed we choose:

| `--speed` | What happens |
|---|---|
| `0` (default) | Time only moves when the next message arrives. A semester takes seconds. |
| `600` | Ten simulated minutes pass every real second. Good for the demo. |

Quiet gaps longer than 12 hours are skipped, so a two-month strike doesn't take real time.

> **Principle: the agent's time is something you pass in, not something it reads off the wall.** That's what makes a replay of last semester behave like the live agent. Later, briefs will fire in the right order on a fast clock too.

Each trace line records two times: `t`, the agent's clock, and `wall`, when the line was really written.

## Part 2: Store once, by a stable id

A message's `id` is a hash of its channel, time, sender and text ([step 1](01-reading-whatsapp-exports.md)). The store uses `INSERT OR IGNORE` on that id, so a message can never be stored twice, however many times it's replayed.

> **Principle: make every step safe to repeat.** If a run is stopped halfway, you simply run it again.

The first real replay took **75 s**, because SQLite saved to disk after every one of the 10,371 inserts. With WAL mode, `synchronous = NORMAL` stays safe against corruption and drops that per-insert sync. The same replay took **5.4 s**.

The schema lives in `store/db.py` as numbered migrations, tracked by SQLite's `user_version`. All the tables in [02](../02-data-model.md) exist from migration 1, so later slices only add code.

## Part 3: Stop means stop

The run is three asyncio tasks: the **feeder** (the source), the **pipeline**, and the **kill switch** watching for `.homing/STOP`. When the stop file appears, every task is **cancelled**. Whatever was pending is dropped, not finished, and the run writes `run_stopped` with the reason.

> **Principle: a kill switch that waits for work to finish isn't a kill switch.** The hackathon's rule is "pending tool calls are cancelled, not finished", and asyncio cancellation gives us exactly that, including for model calls in flight.

## Part 4: One door to the model

Every model call will go through `Gateway.complete()`. In order:

1. **Mask:** registered names become `Person 01` and long numbers become `[number 1]`. The model never sees them. Its answer is unmasked, so a quote maps back to the exact original words, which the quote check needs.
2. **Cache:** the same masked request returns the stored answer, at no cost. Mock mode answers only from the cache.
3. **Budget:** once the run's tokens reach `HOMING_TOKEN_BUDGET`, no new call is made.
4. **Retry:** 408, 409, 429, 5xx, timeouts, dropped connections and **empty answers**, with exponential backoff. Empty answers matter because Meta's models can spend all of `max_tokens` on reasoning ([step 2](02-model-check.md)). Other errors, such as a bad key, fail at once.
5. **Check the shape:** the JSON is validated against the schema. If it doesn't match, the model is told what's wrong and asked once more, then the call fails.
6. **Account:** tokens, reasoning tokens, time and attempts go into `model_calls`, and into the trace.

> **Principle: put every cross-cutting concern in one place.** Masking, cost and retries written in each agent would drift apart. Here they're written once and tested once, against a fake model server.

**A known limit:** only full sender names are masked. A first name alone inside a message ("Thank you Kemi") passes through. We'll check on real data whether that matters. **(confirm)**
