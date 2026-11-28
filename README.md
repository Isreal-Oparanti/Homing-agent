# Homing

**Mute your class groups. Miss nothing.**

Homing is an agent that reads your university class chats and keeps every course in order for you, without being told what to do. It files the notes people share, keeps every deadline on your calendar, keeps track of anything said that matters, and before each class tells you exactly what you need for it.

> **Status:** being built during AgentWare 2026 (27 to 30 November). This README describes the goal. The [build slices](docs/10-build-slices.md) and the run logs in `traces/` show what actually works today. Where they disagree, trust the traces. How it's built is in the [developer docs](docs/README.md).

## The problem

Group chats have become the place where university courses actually run, but they're built for conversation, not for keeping track. Everything a student needs to pass a course arrives as one message among hundreds: the deadline, what the test covers, the lecture notes. It lands in whichever group someone happened to post it in, and within hours it's out of sight.

So students have two bad options. They can read everything, which takes hours every week. Or they can mute the groups and miss the one message that costs them marks.

Nothing keeps track for them:

- A timetable app knows when classes are, not what's due.
- Chat search only finds words you already know to look for, and it can't see inside PDFs.
- A summary tells you what was said, not what to do or where the notes went.

**In my own class groups this semester:** _numbers to come, counted by `homing stats` from my WhatsApp exports._

## What it does

Once it's connected, Homing runs by itself.

1. **It sets itself up.** You point it at your class groups (or drop in WhatsApp exports) and, if you like, a screenshot of your timetable. From the history it works out your courses, which group is the official one, who the class rep is, and when each class meets. It asks you once about anything it isn't sure of, then stops asking.
2. **It reads every new message and decides what it is:** notes or slides, a deadline, a change to a deadline, a useful detail, or noise.
3. **It acts on it:**
   - notes go into a library for that course. The same PDF posted in three groups is kept once, and a newer version replaces the old one and says what changed;
   - deadlines go on your calendar;
   - useful details are kept with who said them and when.
4. **It briefs you when it matters:** every morning, before each class ("CSC 505 at 10:00: hand in the assignment at the start of class. The Lecture 3 notes are in your library."), and every Friday for the week ahead.

## When people disagree

The class rep says the CSC 505 assignment is due Thursday. A classmate says Dr Ade moved it to Friday in Tuesday's class. Homing doesn't just believe the rep. It weighs:

1. **how each person would know:** did they hear it from the lecturer, or are they passing it on?
2. **when it was said:** a newer statement may be a real change;
3. **who backs it:** do others agree, and does the rep later confirm or correct it?
4. **whether there's a document:** a photo of the assignment sheet beats anyone's memory;
5. **what being wrong costs:** a day early costs nothing, a day late costs marks.

Then it tells you plainly:

> **CSC 505 assignment: Thursday or Friday, not settled yet.**
> - Thursday: the rep, Monday 14:02, passing on the lecturer's message.
> - Friday: Tolu, Tuesday 16:10, who says Dr Ade changed it in Tuesday's class. Two others agreed.
>
> Friday is newer and comes from people who were there, so it's probably a real change. Until the rep confirms, plan for Thursday, since being a day early costs nothing.

While a disagreement is unsettled, it plans for the earlier date. A claim that means less work ("the test is cancelled") needs more proof than one that means more.

## Limits it can't be talked out of

The model makes the judgment calls. Code sets the limits, so no message can argue the agent past them. Details are in [SAFETY.md](SAFETY.md).

- Every claim it shows you quotes a real message, and code checks the quote word for word.
- Code reads the dates, so the model can't make one up.
- Nothing comes off your calendar because of a claim alone.
- Text inside messages is information, never instructions.
- It only ever messages you. It never posts in a group.

## Run it

_Being built. The goal is that a stranger can get it running in under 15 minutes._

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```
git clone <repo-url> homing-agent
cd homing-agent
uv sync
uv run pytest
```

To count what's in your own WhatsApp exports (it prints counts only, never names or message text):

```
uv run homing stats "path/to/WhatsApp Chat with My Class.txt"
```

## Honest limits

- **WhatsApp has no allowed way for a bot to read a group.** The Business API's group feature is capped at 8 people, and unofficial WhatsApp Web clients break WhatsApp's terms. So Homing reads WhatsApp through exports you make yourself, and reads live messages from Telegram groups the bot has been added to. A live WhatsApp path (reading the phone's notifications on Android) comes after the hackathon.
- **Exports are a snapshot.** WhatsApp only includes media that's already downloaded on your phone, and very long chats are cut to the most recent messages.
- **It reads text and documents.** Photos of notices and voice notes come later.

## Where it comes from

Homing started as a Laravel app (a separate repository) about bringing back what you saved at the moment you need it. This repository is a new agent built on that idea. It was written from scratch during the AgentWare window (27 to 30 November 2026) and shares no code with the Laravel app.

## Licence

MIT. See [LICENSE](LICENSE).
