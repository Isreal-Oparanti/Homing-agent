# 07 · Security and privacy

Homing reads other people's words: classmates who never signed up for it. That shapes everything here.

## Classmates' messages

- **Real exports stay outside the repo**, in `HOMING_DATA_DIR`. `.gitignore` also blocks `WhatsApp Chat*`, `_chat.txt`, `*.zip`, `/data/` and `.homing/` as a safety net.
- **Masked before any model sees them:** senders' names become stable stand-ins, and phone numbers become `[number 1]` (`privacy.py`, the gateway).
  - **Known gap, found in E1 on 28 Nov:** names written inside messages (a list of students, "Eniola's logbook") and matric numbers like `MEE/2021/007` weren't masked. They reached Meta's models and Claude. The fix is part of slice S3. Until then, only sort what's needed.
- **Real traces stay in `.homing/traces/`.** Only traces from the made-up class are committed.
- **Nothing real goes in the demo video.** The video uses the Telegram test group, where everyone has agreed to take part, and the made-up class.
- **We respect Advanced Chat Privacy.** If a group has it on, we ask the admin, and if they say no we leave the group alone. No screenshots, no copying messages out.
- **When Claude reads real messages during development,** they're masked first, and Isreal is told that this sends the text to Anthropic.

## Secrets

- Keys live only in `.env`, which git ignores. `.env.example` names every key, with no values.
- Before every commit, the staged diff is scanned for key-shaped strings (`LLM_…`, `sk-…`, GitHub and AWS tokens, filled `MODEL_API_KEY=` or `TELEGRAM_BOT_TOKEN=` lines). A committed secret disqualifies the entry.
- Keys are never printed in logs, traces or errors.

## Files

- Attachments from exports are never opened. The reader only checks that they exist.
- Files fetched from Telegram or the drop folder are size-capped (50 MB), copied into `library/` with a cleaned name, and never run.
- Every write path is checked to stay inside `library/` ([05](05-verification.md#policy-verifypolicypy)).

## Who Homing can message

Only the student: `HOMING_STUDENT_TELEGRAM_ID`, enforced in `tools/notify.py`. It never posts in a group, never messages a classmate, and never replies in a chat.

## Kill switch

| Trigger | Effect |
|---|---|
| `homing stop` (writes `.homing/STOP`) | The control task sees it within 1 second |
| `/stop` from the student on Telegram | The same, and the student gets one reply: "Stopped." |
| Token budget reached | The same, with reason `budget` |

On stop, every asyncio task is cancelled: polling, the pipeline, the scheduler and in-flight model calls. Pending tool calls are cancelled, not finished. The run writes `run_stopped` with the reason and exits. `homing run` refuses to start while `.homing/STOP` exists, until `homing stop --clear`.
