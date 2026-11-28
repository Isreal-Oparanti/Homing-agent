# Homing developer docs

Start with the [project README](../README.md) for what Homing is. [PLAN.md](PLAN.md) says what we're building and why. These docs cover how it's built.

| # | Doc | Read it when you're… |
|---|---|---|
| — | [Plan](PLAN.md) | deciding what to build, or checking we haven't drifted |
| 01 | [Architecture](01-architecture.md) | getting the big picture: the process, flows, vocabulary, folder layout |
| 02 | [Data model](02-data-model.md) | touching the database or adding a field |
| 03 | [The agent loop](03-agent-loop.md) | working on setup, sorting, deadlines, alerts or briefs |
| 04 | [Ingestion](04-ingestion.md) | reading a new kind of input: exports, Telegram, the drop folder |
| 05 | [Verification](05-verification.md) | working on quotes, dates, evidence rules or the guards |
| 06 | [Models](06-models.md) | calling the model, writing prompts, watching tokens |
| 07 | [Security and privacy](07-security-privacy.md) | handling classmates' messages, secrets, files or the kill switch |
| 08 | [Testing and evals](08-testing-evals.md) | writing tests, grading the sorter, or running the Trap Pack |
| 09 | [Dev workflow](09-dev-workflow.md) | setting up locally, following conventions, or committing |
| 10 | [Build slices](10-build-slices.md) | picking the next piece of work, or checking we're on time |
| — | [Decisions (ADRs)](adr/) | asking "why did we do it this way?" |
| — | [Steps](steps/) | learning how a finished piece works, and how it was tested |

## Rules for these docs

- **The code follows the docs.** If you change behaviour, update the doc in the same commit.
- **One name per thing.** Use the vocabulary in [01-architecture.md](01-architecture.md#vocabulary), in code and in messages to the student.
- **Decisions get an ADR.** Anything we'd argue about twice goes in `adr/`.
- **Mark guesses.** Anything not yet confirmed is marked **(confirm)**. Remove the mark once it's checked.
- **Every finished slice gets a step doc** in `steps/`: what works now, what was tested for real, and how it works, with the principles it follows.
