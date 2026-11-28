# ADR 0002: Any OpenAI-style endpoint, built on Meta's models

**Status:** accepted · 27 Nov 2026

## Context
Isreal can't pay for a new API key. He has leftover credit on Meta's API from the Meta hackathon, which uses the OpenAI-style chat completions format at `https://api.meta.ai/v1`. Judges are unlikely to have a Meta key, the rules say never to ask for theirs, and the FAQ says to keep test runs cheap (free tiers, mock mode, recorded traces).

## Decision
- One gateway that speaks OpenAI-style chat completions, configured by `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_SORT` and `MODEL_JUDGE`.
- We build and test with `muse-spark-1.3` for both sorting and judgment. `muse-ember-1.0` was faster, but it missed 3 of 14 deadlines in eval E1 (28 Nov).
- Judges can use any OpenAI-style key they have, a free local model through Ollama, or **mock mode** (`homing replay --mock`), which answers from a recorded cache of the made-up class.
- AGENT.md names the models we actually used.

## Consequences
- No provider-specific features beyond JSON-schema output. Images go in as base64 data URLs.
- Meta shows no balance, so the gateway counts tokens and enforces a per-run token budget.
- The answers' quality may differ on a judge's model. Code checks every answer anyway ([ADR 0003](0003-proof-rule.md)), so a weaker model drops more answers rather than inventing facts.
