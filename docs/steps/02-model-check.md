# Step 2: Checking the models before building on them

**What works now:** `scripts/smoke_models.py` sends one batch of 20 made-up class messages, and one small image, to each model in `.env`. It prints the time, the tokens, whether the JSON was valid, and each label next to whether its quote really appears in the message.

**Tested for real:** on 28 Nov, against Meta's API with `muse-ember-1.0` and `muse-spark-1.3`. The full table is in [06-models.md](../06-models.md#s0-results-28-nov-20-made-up-class-messages-scriptssmoke_modelspy).

---

## Part 1: Why check first

Every later slice assumes things about the model: that it returns valid JSON, that it copies quotes exactly, how long a batch takes, and whether it can read pictures. If any of those is wrong, the gateway, the sorter and the cost estimates are all built on sand.

> **Principle: measure the dependency before designing around it.** Half an hour here saves rebuilding the gateway later.

## Part 2: What we learned

1. **Reasoning tokens are most of the output.** Ember used 1,453 of its 2,557 output tokens on thinking. So `max_tokens` must be generous (8,000 for a batch of 20). An empty answer means it ran out, not that it had nothing to say.
2. **Both models quote exactly when asked.** 40 of 40 quotes were found word for word. The proof rule ([ADR 0003](../adr/0003-proof-rule.md)) will still check every one, but it shouldn't drop many.
3. **Faster isn't free.** Ember is 3.5× faster, but it got three of the most important labels wrong on this sample. The S2 eval on real messages decides which model sorts. It isn't decided on 20 made-up lines.
4. **Don't trust image reading yet.** Spark called a red square white. We test both on real screenshots before using either for timetables or notices.

> **Principle: one small sample tells you what to measure next, not what to conclude.**
