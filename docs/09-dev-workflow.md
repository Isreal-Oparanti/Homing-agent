# 09 · Dev workflow

## Repository layout

```
homing-agent/
  README.md · AGENT.md · SAFETY.md   # for judges
  LICENSE · .env.example · .agentware.toml
  pyproject.toml · uv.lock           # uv-managed, exact versions in the lock
  docs/                              # this folder
  src/homing/
    cli.py                           # argument parsing only; calls commands/
    commands/     inputs.py (stats, replay, drop) · agent.py (run, setup, deadlines, watch, stop) · library.py (library, search) · cases.py (case) · demo.py (demo)
    config.py                        # .env → Settings
    records.py                       # Message, Attachment (built)
    privacy.py                       # masking (built)
    stats.py                         # export counts (built)
    clock.py                         # real and fast clocks
    store/        db.py (schema, migrations) · repo.py (Store: messages, profile, runs) · deadlines.py · library.py
                  cases.py · models.py · common.py   # Store's parts; every SQL statement lives in store/
    sources/      whatsapp.py (built) · telegram.py · drop_folder.py · replay.py
    agent/        loop.py (the pipeline) · replay_run.py · live.py · sort.py · judge.py · setup.py · alerts.py
                  briefs.py · messages.py · replies.py · class_updates.py
                  cases.py (the planner loop) · case_desk.py (which deadlines get a case, and when)
                  case_tools.py (its tools) · kit.py (the study kit)
    tools/        library.py · calendar.py · notify.py      # the only code that acts
    reading/      pages.py · compare.py · notes.py · pdf_writer.py   # what's inside study files
    verify/       quotes.py · dates.py · evidence.py · injection.py · policy.py · people.py
    llm/          gateway.py · schemas.py · prompts/
    audit/        trace.py · monitor.py · killswitch.py
  tests/                             # see 08
  traces/                            # committed traces, made-up class only
  .homing/                           # runtime: db, library, calendar, real traces (git-ignored)
```

**Module rules:**
- **Dependencies run one way:** `cli → agent → tools · reading · verify · llm · sources · audit → store · records`. `reading/` may use `llm/` and `verify/`; shared record shapes, `Page` included, live in `records.py`.
- `verify/` imports nothing from the app except `records`.
- **Only `tools/` acts on the world.** `agent/` decides, and `tools/` does.
- **Small files.** If a file passes about 400 lines, split it.

## Local setup

```powershell
uv sync
copy .env.example .env      # then fill in MODEL_API_KEY
uv run pytest
uv run homing stats "C:\path\to\WhatsApp Chat with X.txt"
```

When reading real exports, run Python isolated (`.venv\Scripts\python.exe -I -m homing …`), because exports are untrusted files.

## Conventions

- **Python:** 3.13 or newer (the version it's tested on), type hints everywhere, dataclasses for records, `httpx` for HTTP, standard-library `sqlite3`. No framework.
- **Dependencies:** as few as possible, exact versions in `uv.lock`.
- **Logging:** no stray `print` outside `cli.py`. Agent activity goes to the trace.
- **Errors:** `GuardBlocked(reason)` for refusals, `ExportError` for bad inputs. Messages are in plain language.
- **Naming:** use the [vocabulary](01-architecture.md#vocabulary).

## Git

- **Branch:** work on `main`. We're solo and the deadline is short.
- **Commits:** small, with conventional prefixes: `feat(verify): …`, `fix(sources): …`, `docs: …`, `test: …`, `chore: …`.
- **Commit locally. Push only when Isreal says so.**
- **Commits are Isreal's own:** no `Co-Authored-By` lines or any AI attribution. CLAUDE.md, AGENTS.md and `.claude/` are never committed. (AGENT.md is the hackathon's description of the agent, and is committed.)
- **Before each commit:** run the tests, scan the staged diff for secrets, and update the docs the change touched.

## Definition of done, for each slice

1. Its **Done when** check passes on real data, not mocks.
2. Its tests exist and pass.
3. It writes trace events for everything it does.
4. The docs it touched are updated, and its **(confirm)** marks are resolved.
5. Its step doc is written in `docs/steps/`.
