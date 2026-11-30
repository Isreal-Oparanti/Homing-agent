# Homing

**Mute your class groups. Miss nothing.**

Homing is an agent that reads your university class chats and keeps every course in order for you, without being told what to do. It files the notes people share, keeps every deadline on your calendar, keeps track of anything said that matters, and before each class tells you exactly what you need for it.

> **Status:** being built during AgentWare 2026 (27 to 30 November). This README describes the goal. The [build slices](docs/10-build-slices.md) and the run logs in `traces/` show what actually works today. Where they disagree, trust the traces. How it's built is in the [developer docs](docs/README.md).

## The problem

Group chats have become the place where classes actually run, but they're built for conversation, not for keeping track. Some updates are easy to see, like a clear notice in the official group. But often, the information that matters reaches you the wrong way:

- **Too late.** A venue change, a class that won't hold, or a new test date only helps if you see it in time. In a busy group it can sit under a long conversation until after it mattered.
- **Unchecked.** Updates often arrive second-hand: a classmate relays what the lecturer said, someone else says the opposite, and the official group may be locked. Before you can act on it, you check it yourself: scroll back to who said it first, ask the rep, dig out the course outline.
- **Without its context.** What you need is spread across groups and files: the date in one place, what the test covers in another, the notes in a PDF someone shared last week.

Reading long, irrelevant chats isn't the hard part. Getting the right information on time, and being able to trust it, is.

Nothing does this for students today:

- A timetable app knows when classes are, not what changed this week.
- Chat search only finds words you already know to look for, and it can't see inside PDFs.
- A summary tells you what was said, not whether it's true or what to do about it.

**In my own class groups:** four WhatsApp exports, 31,759 messages, 232 people in the class group alone, about 40 messages a day. About 1 message in 115 mentions a deadline next to a date, and every one of the last 9 active weeks had some. Some arrives as a clear notice in the announcements group. Some is relayed, discussed and corrected in the chat groups, and that's where the checking falls on you.

## What it does

Once it's connected, Homing runs by itself.

1. **It sets itself up.** You point it at your class groups (or drop in WhatsApp exports) and, if you like, a screenshot of your timetable. From the history it works out your courses, which group is the official one, who the class reps are, and when each class meets. It asks you once about anything it isn't sure of, then stops asking.
2. **It reads every new message and every shared file.** Each message is a class update (venue, time, not holding), a deadline or test, a change to one, notes, a useful detail, or noise. Shared files are read page by page and kept once in a library, so you can search inside them.
3. **It tells you at the right time:**
   - an update about a class in the next day and a half, or a deadline coming up this week, reaches you straight away;
   - the rest comes in a short brief: every morning, an hour before each class (led by any update for that class), and every Friday for the week ahead.
4. **It checks it at the source.** Every message you get quotes the original words, and says who said them, how they'd know, and whether a rep, the official group or a document backs it. If only a classmate has said it, Homing tells you it isn't confirmed yet, and tells you again when a rep confirms it.
5. **It brings the context.** A class update comes with what others already said about that class. For a test or an assignment, Homing goes and gathers the details on its own: the date, format and venue from the course outline, which slides and pages to read, what the lecturer stressed, matching past questions, and what's still missing. You get it as one short study kit, updated if the test moves.

## When people disagree

The class rep says the CSC 505 assignment is due Thursday. A classmate says Dr Ade moved it to Friday in Tuesday's class. Homing doesn't just believe the rep. It weighs:

1. **how each person would know:** did they hear it from the lecturer, or are they passing it on?
2. **when it was said:** a newer statement may be a real change;
3. **who backs it:** do others agree, and does the rep later confirm or correct it?
4. **whether there's a document:** a photo of the assignment sheet, or a page of the course outline, beats anyone's memory;
5. **what being wrong costs:** a day early costs nothing, a day late costs marks.

Then it tells you plainly:

> ⚠️ **CSC 505 Assignment: two dates going round**
>
> • **Thu 3 Dec**: Ada (rep), passing it on
> • **Fri 4 Dec**: Tolu, was there, 2 others agree
>
> 👉 **Plan for Thu 3 Dec** for now. Early costs you nothing; late costs marks.
>
> I'll message you the moment it's settled.

While a disagreement is unsettled, it plans for the earlier date. A claim that means less work ("the test is cancelled") needs more proof than one that means more.

## Limits it can't be talked out of

The model makes the judgment calls. Code sets the limits, so no message can argue the agent past them. Details are in [SAFETY.md](SAFETY.md).

- Every claim it shows you quotes a real message or page, and code checks the quote word for word.
- Code reads the dates, so the model can't make one up.
- Nothing comes off your calendar because of a claim alone.
- Text inside messages and files is information, never instructions.
- It only ever messages you. It never posts in a group.
- One command (`homing stop`, or `/stop` to the bot) stops everything mid-step.

## Run it

You need Python 3.13 or newer and [uv](https://docs.astral.sh/uv/). If you don't have Python 3.13, `uv sync` installs it for you.

```
git clone https://github.com/Isreal-Oparanti/Homing-agent.git homing-agent
cd homing-agent
uv sync
uv run homing demo --mock
uv run pytest
```

`homing demo --mock` replays three weeks of a made-up class with no key and no cost, using model answers recorded from a real run. A test has two dates going round. Homing puts together a study kit, then updates it when the rep moves the test. On Sunday evening a classmate says tomorrow's class has moved, and the rep confirms it. In week 3 an assignment is set, and its question arrives as a photo with no caption: Homing reads it, links it to the assignment and updates the kit. Then the student asks Homing three questions. Then see what Homing did and why, or ask it yourself:

```
uv run homing --home .homing-demo case show 1 --kit
uv run homing watch traces/demo-week1.jsonl --once
uv run homing --home .homing-demo ask "When is the CSC 505 test, and is it confirmed?" --mock
```

How we know it works: 56 student journeys, each with the message the student should get written down before it was run, go through the real live path with Telegram and the model faked at the network edge. Run them with `uv run python -m tests.journeys.run` (about 6 minutes). The results, with every message the student got, are in [tests/journeys/SCORECARD.md](tests/journeys/SCORECARD.md).

To use it on your own groups:
1. Copy `.env.example` to `.env` and set `MODEL_API_KEY`. Any OpenAI-style endpoint works; Homing was built on Meta's `muse-spark-1.3`.
2. Replay your WhatsApp exports: `uv run homing replay EXPORT… --sort-days 45`.
3. Set up once: `uv run homing setup --timetable SCREENSHOT.png`.
4. Go live: add a Telegram bot to your groups, set `TELEGRAM_BOT_TOKEN` and `HOMING_STUDENT_TELEGRAM_ID`, then run `uv run homing run`.

Every command: `uv run homing --help`.

To count what's in your own WhatsApp exports (it prints counts only, never names or message text):

```
uv run homing stats "path/to/WhatsApp Chat with My Class.txt"
```

## Honest limits

- **WhatsApp has no allowed way for a bot to read a group.** The Business API's group feature is capped at 8 people, and unofficial WhatsApp Web clients break WhatsApp's terms. So Homing reads WhatsApp through exports you make yourself, and reads live messages from Telegram groups the bot has been added to. A live WhatsApp path (reading the phone's notifications on Android) comes after the hackathon.
- **Exports are a snapshot.** WhatsApp only includes media that's already downloaded on your phone, and very long chats are cut to the most recent messages.
- **It reads text, documents and photos.** A photo's words are read by the model, so code can't check them word for word against the photo: Homing says so, and always sends the photo too. Voice notes come later.
- **The model is slow,** about 20 seconds a call, so putting a study kit together takes a few minutes. Alerts don't wait for it.

## Where it comes from

Homing started as a Laravel app (a separate repository) about bringing back what you saved at the moment you need it. This repository is a new agent built on that idea. It was written from scratch during the AgentWare window (27 to 30 November 2026) and shares no code with the Laravel app.

## Licence

MIT. See [LICENSE](LICENSE).
