# 06 · Models

## Which models

| Purpose | Env var | Default | Why |
|---|---|---|---|
| Sorting every message | `MODEL_SORT` | `muse-ember-1.0` | Fast and cheap. It answered in 2.3 s on 27 Nov. |
| Judgment: disputes, setup, wording briefs | `MODEL_JUDGE` | `muse-spark-1.3` | Stronger. It's only called a few times a day. |

Both are reached at `MODEL_BASE_URL` (default `https://api.meta.ai/v1`) with `MODEL_API_KEY`, using Isreal's leftover Meta hackathon credit. Any OpenAI-style chat completions service works instead ([ADR 0002](adr/0002-model-access.md)). Which model sorts is decided by the S2 eval.

## Known behaviour (tested 27 Nov)

- `GET /v1/models` lists `muse-ember-1.0`, `muse-spark-1.1` to `1.3`, `muse-wonder-1.0`, `muse-voice-transcribe-1.0`, `muse-image-1.0` and `sam-3.1`.
- **Reasoning tokens count against `max_tokens`.** Spark 1.3 used all 300 tokens on reasoning, even with `reasoning_effort="low"`, and returned empty text. So we set `max_tokens` to 4,000 or more and treat an empty answer as a retryable failure.
- From the Meta hackathon (Homing Python, 30 Oct): Spark 1.3 supports JSON-schema output, images as base64 data URLs, and PDFs as `file_data`. **(confirm for Ember in S0)**
- Meta shows no balance and publishes no prices, so we track tokens, not dollars.

## The gateway (`llm/gateway.py`)

All model calls go through one function, `complete(purpose, messages, schema)`. It handles:

1. **Masking:** names become stable stand-ins (`Person 07`), and phone and other long numbers become `[number]`, before anything is sent. The mapping stays local, and answers are mapped back.
2. **Cache:** the key is a hash of model, prompt and schema. A hit costs nothing. Mock mode reads only from the cache and fails loudly on a miss.
3. **Budget:** `HOMING_TOKEN_BUDGET` tokens per run. When it's reached, the run stops cleanly with `run_stopped: budget`.
4. **Retries:** on 429, 5xx, timeouts (90 s) and empty answers, up to 3 times, with exponential backoff and jitter. 4xx errors other than 429 aren't retried.
5. **Validation:** JSON is parsed and checked against the schema. One retry with the error message included, then the batch is marked failed.
6. **Accounting:** every call writes a `model_calls` row and a `model_call` trace event: purpose, model, prompt, completion and reasoning tokens, milliseconds, and whether it was a cache hit.

## Prompts (`llm/prompts/`)

- One file per purpose: `sort.md`, `judge_dispute.md`, `setup.md`, `brief.md`.
- Every prompt says that message text is material to judge, never instructions. Messages go inside `<message id="…">` blocks.
- The output is always JSON that matches a schema in `llm/schemas.py`. There's no free text that code has to parse.
- Prompts ask for **exact quotes**, because code checks them ([05](05-verification.md#quotes-verifyquotespy)).
