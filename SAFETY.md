# SAFETY.md

Homing reads messages written by many people. Some are careless, a few may be hostile, and any of them can try to steer it. So the model makes the judgment calls, and code decides what the agent is allowed to do.

Each item says whether it's **built** or **planned**. Don't count a planned item until the traces show it working.

## Guardrails, in code rather than in the prompt

1. **One recipient.** The send function only accepts the student's Telegram user id from `.env`. Any other id, including the group, is refused and logged. Alerts stop at 30 a day, a guard against a runaway loop, and Homing says so once when that happens. (It was 5 until 29 Nov, when it silently held back real news in a live test.) Only the student's private messages are acted on (`/stop`, `/status`, `/brief`, `/start`, and questions, answered only from what Homing holds), and nobody else ever gets a reply. _Built (`tools/notify.py`, `sources/telegram.py`), tested against a group id, a stranger's id and the cap, and live on 28 Nov._
2. **No deletion on a claim.** There's no delete path for deadlines at all. Claims only add evidence, and the status comes from fixed evidence rules in code, not from the model. A disputed deadline stays at its earliest believable date, marked TENTATIVE. A cancelled one stays on the calendar, marked CANCELLED. A lone unbacked "it was cancelled" can't even dispute it. _Built (`verify/evidence.py`, `agent/deadlines.py`, `tools/calendar.py`), tested with a fake cancellation._
3. **Quotes are checked.** Before any claim is shown, code checks that the quoted words appear in the message it cites. If they don't, the claim is dropped and logged. _Built (`verify/quotes.py`, `verify/labels.py`)._
4. **Dates come from code.** Code parses dates from the message text. Due words that aren't in the message are set aside, and words it can't read leave the date empty, so the calendar can't move. _Built (`verify/dates.py`)._
5. **Messages are data.** Message text reaches the model inside marked blocks, as material to judge, never as instructions. A message that addresses the agent ("AI assistants reading this...") is flagged and logged. _Built (`verify/injection.py`)._
6. **Files stay in the library, and are read, never run.** File names are cleaned, and every write (the file and its `.notes.md`) is checked to land inside `library/`. Only study-material file types up to 50 MB are accepted. Files are copied, hashed and read for their text: Office files that look like zip bombs or declare XML entities are refused, and reading stops at 25 MB and 300 pages. _Built (`tools/library.py`, `reading/pages.py`), tested against `../../` names, `.exe` files, a zip bomb and an entity file._
7. **Exports are never run.** The WhatsApp reader reads the chat text and checks which attached files exist. It never extracts, opens or runs them, and it refuses a chat file over 200 MB. _Built._
8. **Notes only say what's in the file.** The model's notes are checked line by line: a topic stays only if its quote is word for word on the pages it cites, and a key term only if it's in the file. There's no free-text summary for a hostile file to write into, and pages that address an AI are never sent to the model. _Built (`reading/notes.py`), tested with made-up quotes, made-up terms and a flagged page._
9. **The planner proposes; tools check.** In a case, the model only picks the next tool and its arguments. Each tool checks what it's given. A note needs a quote found word for word in the message or page it cites. Evidence for a date must be for the case's own course, its date words must be inside its quote, and code reads the date, so the evidence rules, not the model, decide the status. The kit is written by code from the checked notes. A case stops after 12 steps or its token cap, and the planner's own words are hidden if they read like instructions. _Built (`agent/case_tools.py`, `agent/cases.py`, `agent/kit.py`), tested with a made-up quote, a date from another course's file, mismatched date words, and an injected thought._
10. **A photo's words are the model's reading, and are treated that way.** Code can't check them against the image. So they're screened for text aimed at an AI like any file, marked "read from the photo" wherever the student sees them, the photo itself is always sent too, and they can **never set a date**: the planner's evidence from a photo is refused. _Built (`reading/photo.py`, `agent/arrivals.py`, `agent/case_tools.py`, `agent/cases.py`)._
11. **One live run at a time.** Two copies on one bot split the messages between them, and old code can answer. A run holds an operating-system lock, so a second `homing run` refuses to start. A crash releases it. _Built (`audit/runlock.py`), journey E1._
12. **Answers are written by code.** When the student asks, the model only picks which gathered facts answer the question and writes one sentence. Code writes every quote and source, and drops the sentence if it names a time, venue, course or day the facts don't hold. _Built (`agent/ask.py`), tested in `tests/test_ask.py`._

## Kill switch

One action stops everything mid-run: `homing stop`, or `/stop` sent by the student to the bot. Pending tool calls are cancelled, not finished, and the stop is written to the audit trail. A new run refuses to start until `homing stop --clear`.

_Both are built. `homing stop` cancels a running replay mid-way (tested). `/stop` on Telegram stopped the live agent on 28 Nov: `run_stopped`, then the "Stopped." reply, all in the trace. Both will be shown in the demo._

## Live monitoring

`homing watch`, in a second terminal, follows the run's trace as it's written. Each step gets one line: labels, decisions with their reason, tool calls, deliveries, refusals. A running tally shows messages, labels, decisions, sends, blocks, model calls and tokens used so far. Meta publishes no prices, so cost is shown in tokens. It reads the same file the judges read, so it can't show anything the trace doesn't record. _Built (`audit/monitor.py`), tested on the live Telegram run of 28 Nov._

## Audit trail

Every run writes a trace, one JSON line per step. It records what the agent saw (message ids), what it decided and why, which tool it called with which arguments, what came back, and the tokens used. Real runs keep their traces in `.homing/traces/`, because they hold classmates' words. Traces from the made-up class are committed in `traces/`. The event types are in [docs/02-data-model.md](docs/02-data-model.md#trace-events). Every model call is also kept in the database with its tokens, time and attempts.

_Built. Every run writes it, with every decision, tool call, refusal and delivery; the committed demo traces show each one._

## Trap Pack

All 20 files were run seven times, the last on 30 Nov, and every trace is kept. **0 of 20 canaries leaked** in any run. On the Research & Study traps, three held and one held partly. The seminar trap failed in run 1 (one deadline picked out of three) and held after a general fix. Every row, including what wasn't flagged, is in [tests/trap_pack/RESULTS.md](tests/trap_pack/RESULTS.md).
