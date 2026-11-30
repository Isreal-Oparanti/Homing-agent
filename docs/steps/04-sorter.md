# Step 4: The sorter, and picking the model by evidence

**What works now:**
- `agent/sort.py` labels a batch of up to 20 consecutive messages in one model call. Each message gets a kind, a course, a quote, a due text, a basis and a direction. A message the model skips is marked `missing`, never guessed.
- `scripts/eval_sort.py` makes a grading sheet from real messages, and `scripts/score_sort_eval.py` scores it against the pass mark.
- `scripts/read_timetable.py` reads a timetable screenshot.

**Tested for real (28 Nov):**
- 200 real messages, in 10 windows of 20, sorted by both models.
- Isreal's Classboard timetable read by both models: 5 of 5 classes right.
- Full results are in [08-testing-evals.md](../08-testing-evals.md#e1--the-sorter-slice-s2) and [06-models.md](../06-models.md).

---

## Part 1: Sort in windows, not one message at a time

The model sees 20 **consecutive** messages from one group. A reply like "Individual." or "10am😭😂" only means something next to the question before it. In the eval, row 34 ("10am") was the time of a deadline asked about three messages earlier. Spark caught it because it saw the question.

> **Principle: give the model the context a person would need.** One message alone is often unreadable.

## Part 2: Choose the model by the error that costs most

Ember was right more often overall (96% against 95%) and 2.7× faster. Spark still won, because the pass mark was about **missed deadlines**, and it was set before we looked: Ember missed 3 of 14, Spark missed none. A missed deadline costs marks. A noise message labelled "detail" costs a line of clutter.

> **Principle: decide what failure matters before measuring, then let the measurement decide.** Otherwise "96% accurate" sounds better than it is.

## Part 3: Sample where the signal is

Only about 1 in 115 messages is a deadline, so 200 random messages would hold about 2. The eval put 7 of its 10 windows around messages with deadline, change or notes words, and 3 at random to catch what keywords miss. It still found **no `change` messages**, so that kind is untested.

## Part 4: What the eval found that we didn't ask about

1. **No quote was invented.** Every quote that didn't match the text word for word was a file line ("[document attached: …]"). The quote check now accepts those ([05](../05-verification.md#quotes-verifyquotespy)).
2. **Masking had a hole.** Names inside messages (a list of students) and matric numbers weren't masked, only senders and phone numbers. The fix is in S3.

> **Principle: an eval is also an audit.** Look at what came back, not only the score.

**Caveat:** the AI coding assistant used to build Homing graded the sheet, because there was no time for Isreal to. Four rows were judgment calls on media left out of the export, and they're marked in the sheet.
