# 07 · Security and privacy

Homing reads other people's words: classmates who never signed up for it. That shapes everything here.

## Classmates' messages

- **Real exports stay outside the repo**, in `HOMING_DATA_DIR`. `.gitignore` also blocks `WhatsApp Chat*`, `_chat.txt`, `*.zip`, `/data/` and `.homing/` as a safety net.
- **Masked before any model sees them** (`privacy.Masker`, applied in the gateway):
  - senders' names become `Person 01`;
  - runs of two or more capitalised name-like words inside messages become `[name 1]`;
  - matric numbers like `MEE/2021/007` become `[id 1]`;
  - phone and other long numbers become `[number 1]`.

  Everything is put back exactly in the model's answer, so quotes still check. Lecturers' names after Dr or Prof are kept on purpose, because who said something is evidence.
  - **History:** E1 (28 Nov) ran before names-in-text and matric masking existed, so a few of those reached Meta's models and the AI coding assistant used to build Homing. Fixed in S3 the same day.
  - **Still not masked:** a single first name on its own ("Thank you Kemi").
- **Real traces stay in `.homing/traces/`.** Only traces from the made-up class are committed.
- **Nothing real goes in the demo video.** The video uses the Telegram test group, where everyone has agreed to take part, and the made-up class.
- **We respect Advanced Chat Privacy.** If a group has it on, we ask the admin, and if they say no we leave the group alone. No screenshots, no copying messages out.
- **When the AI coding assistant used to build Homing (Anthropic's Claude) reads real messages during development,** they're masked first, and Isreal is told that this sends the text to Anthropic. Homing itself never calls it: at run time the only model is Meta's `muse-spark-1.3`.

## Secrets

- Keys live only in `.env`, which git ignores. `.env.example` names every key, with no values.
- Before every commit, the staged diff is scanned for key-shaped strings (`LLM_…`, `sk-…`, GitHub and AWS tokens, filled `MODEL_API_KEY=` or `TELEGRAM_BOT_TOKEN=` lines). A committed secret disqualifies the entry.
- Keys are never printed in logs, traces or errors.
  - Every trace line is redacted for key- and token-shaped strings (`privacy.redact_secrets`).
  - The Telegram client never puts its request URL, which contains the bot token, in an error. A review on 28 Nov found that a failed file download would have done exactly that.

## Files

- Attachments from exports are never opened. The reader only checks that they exist.
- Files fetched from Telegram or the drop folder are size-capped (50 MB), copied into `library/` with a cleaned name, and never run.
- Every write path is checked to stay inside `library/` ([05](05-verification.md#policy-verifypolicypy)), including each `<file>.notes.md`.
- Study files are read for their text only ([04](04-ingestion.md#reading-study-files-layer-1-built)). Macros are never touched. Zip bombs and XML entities are refused, and reading is capped at 25 MB and 300 pages.
- **Course files are masked differently from chats.** Before a file's text goes to the model, matric numbers and long numbers (phones) are masked, but capitalised words are kept, because a handout's headings ("Process Scheduling") are terms, not people. A class list inside a handout would therefore keep its names: that's a known limit.

## Who Homing can message

Only the student: `HOMING_STUDENT_TELEGRAM_ID`, enforced in `tools/notify.py`. It never posts in a group, never messages a classmate, and never replies in a chat.

## Kill switch

| Trigger | Effect |
|---|---|
| `homing stop` (writes `.homing/STOP`) | The control task sees it within 1 second |
| `/stop` from the student on Telegram | The same, and the student gets one reply: "Stopped." |
| Token budget reached | The same, with reason `budget` |

On stop, every asyncio task is cancelled: polling, the pipeline, the scheduler and in-flight model calls. Pending tool calls are cancelled, not finished. The run writes `run_stopped` with the reason and exits. `homing run` refuses to start while `.homing/STOP` exists, until `homing stop --clear`.
