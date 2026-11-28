# ADR 0003: Models propose, code decides

**Status:** accepted · 27 Nov 2026 (carried over from Homing Python's ADR 0004)

## Context
A model that weighs who to believe can be talked into believing the wrong person, or can make up a date. A student who misses a deadline because the agent was confidently wrong is worse off than with no agent. The hackathon gives a bonus point for guardrails enforced in code, not in the prompt.

## Decision
- Every claim shown to the student carries a quote that code found in the message.
- Dates are parsed by code from the words. The model's date is only compared against it.
- Statuses (settled, disputed, cancelled) are computed by code from the evidence rules. The model only words the explanation, and code checks the wording's quotes and dates.
- Only `tools/` acts, and each tool enforces its own limits: one recipient, no deletes, only inside the library, ask only during setup.
- An answer that fails a check is dropped and logged, never guessed.

## Consequences
- Homing sometimes says less than the model "knows". That's intended.
- `verify/` is pure code with no model calls, and it's the most heavily tested module.
