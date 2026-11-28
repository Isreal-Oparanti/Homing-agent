# ADR 0005: Weigh evidence, not rank, and play safe while unsure

**Status:** accepted · 27 Nov 2026

## Context
The first draft said "the rep's date wins". Isreal pointed out that a classmate who was in the room when the lecturer changed the date may know better than a rep passing on an older message. Dismissing them would make Homing wrong in exactly the cases that matter. But a model that weighs evidence freely can be argued with, for example by a fake message saying "the test is cancelled".

## Decision
- Each claim gets a weight from code: how the person would know, recency, agreement, documents, and the official channel or rep ([05](../05-verification.md#evidence-rules)).
- Status comes from the weights by fixed rules. A big enough margin settles it; otherwise it's disputed.
- While disputed, plan for the earliest date with real support.
- A claim that means less work needs the rep, the official channel or a document.
- Nothing is ever deleted. The student always sees both sides with quotes.

## Consequences
- Some deadlines stay disputed until the rep speaks. That's honest, and safer than guessing.
- The weights are a guess until they're tuned on real conflicts in slice S5.
