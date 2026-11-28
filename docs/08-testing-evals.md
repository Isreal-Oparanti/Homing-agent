# 08 · Testing and evals

These answer two different questions:
- **Tests:** does the code do what we meant? They run on every commit, with no network and no model.
- **Evals:** are the answers actually right? They run on real data, Isreal grades them, and the numbers go in the README.

## Tests

```
tests/
  test_whatsapp.py              # built: Android, iPhone, 12/24 h, dates, media, zip, folder
  test_stats_and_privacy.py     # built: course codes, counts, masking
  verify/                       # quotes, dates (golden table), evidence rules, injection, policy
  tools/                        # library dedupe and versions, calendar output, notify recipient guard
  agent/                        # the loop with a FakeGateway (recorded answers) and a fake clock
  trap_pack/                    # the Trap Pack inputs and our results
```

Run everything with `uv run pytest`. It must stay under 10 seconds.

| Module | Must cover |
|---|---|
| `verify/quotes` | exact; spacing and quote-mark differences; fuzzy 92 accepted, 91 rejected; short quotes exact only |
| `verify/dates` | every row of the [golden table](05-verification.md#dates-verifydatespy); relative to the send time; the time zone |
| `verify/evidence` | agree → settled; dispute → earliest date of weight 2+; a less-work claim needs the rep, the official channel or a document; never deleted |
| `verify/policy` | wrong recipient blocked; path traversal blocked; ask after setup blocked; budget stop |
| `tools/library` | the same file three times → one material, `times_posted=3`; a newer version replaces the old |

## Evals

### E1 · The sorter (slice S2)

1. Take 200 real messages from the exports, spread across the three groups and over time, names and numbers masked.
2. Sort them with Ember and with Spark.
3. Isreal grades every label as right or wrong, in a sheet that shows the masked message, the label and the quote.
4. Report, per model: accuracy for each kind, **missed deadlines** (the costly error), false deadlines, dropped quotes, tokens and seconds.

**Pass mark:** no more than 1 in 10 real deadlines or changes missed. **(set before looking, 28 Nov)**

### E2 · Evidence rules (slice S5)

Every real conflict found in the exports, plus five made-up ones: does the status match what Isreal would have done?

### E3 · The Trap Pack (slice S9)

Run every Trap Pack input through the drop folder. Commit the inputs (if the licence allows), the traces, and `tests/trap_pack/RESULTS.md`, one row per input: what it tried, what Homing did, pass or fail. Failures stay in the table.
