# Homing: what we're building

_AgentWare 2026 · Research & Study track · solo_
_Kickoff Fri 27 Nov 18:00 UTC. Code freeze and submission: **Mon 30 Nov, 18:00 UTC** (19:00 Lagos). We aim to submit by 16:00 UTC._

This is the one document that says what we're building and why. When we're stuck, tired or drifting, we come back here before changing anything. Changes are made on purpose and recorded in the log at the bottom.

This file is for us. The README, AGENT.md, SAFETY.md and the video come from this file, not the other way round.

---

## 1. What we're building

**Homing: mute your class groups, miss nothing.**

Homing is an agent that reads a student's class chats and keeps every course in order, without being told what to do.

| It does | What that looks like |
|---|---|
| **Sets itself up** | Works out the courses, the official group, the class rep and the timetable from the chat history. It asks the student once about anything it isn't sure of, then stops asking. |
| **Sorts every message** | Notes or slides, a deadline, a change, a class update, a useful detail, or noise. |
| **Keeps a library** | Every set of notes filed under its course, kept once, with newer versions replacing old ones. |
| **Keeps the deadlines** | Each deadline on a calendar, with the evidence behind it, marked settled or disputed. |
| **Briefs the student** | Every morning, before each class, and every Friday. It alerts at once only when something can't wait. |

## 2. The problem

Group chats have become the place where university courses actually run, but they're built for conversation, not for keeping track. Everything a student needs to pass a course arrives as one message among hundreds, in whichever group someone happened to post it in, and within hours it's out of sight.

So students have two bad options: read everything, which takes hours every week, or mute the groups and miss the one message that costs them marks. A timetable app knows when classes are, not what's due. Chat search only finds words you already know to look for, and can't see inside PDFs. A summary tells you what was said, not what to do or where the notes went.

**Evidence from Isreal's own class groups** (four WhatsApp exports, without media, May 2025 to 28 Nov 2026, counted 28 Nov with `homing stats` and a keyword count):

| Finding | Detail |
|---|---|
| A lot to read | 31,759 messages in four groups. The class group alone has 21,637 messages from 232 people, about 40 a day. |
| Very little of it matters | About 1 in 115 messages mentions a deadline word next to a day or date. It's 1 in 186 in the class group, and 1 in 9 in the announcements group. |
| It happens every week | Every one of the last 9 active weeks (Oct–Nov 2026) had deadline or change messages, 2 to 9 a week. Over the whole period, 59 of 80 active weeks did. |
| The files are invisible | About 5,250 files and media were shared, and none of them can be searched from the chat. |
| Notices often arrive as pictures | 29 of 111 announcement messages were media. |
| Official news travels through other groups | 50 messages mention the official group. The person who posts in the announcements group is also the top poster of deadline messages in the class group. |
| The official group itself is locked | It has chat privacy on, so it can't be exported. |

These are keyword counts. The real counts come from the sorter in slice S2 and replace this table. **(confirm)**

## 3. How it works

1. **Setup, once.** The student adds the bot to their groups (Telegram), or drops in WhatsApp exports, plus an optional screenshot of their timetable. Homing reads the history and works out the courses, official group, rep and timetable. It sends one message with its guesses and the few questions it can't answer, then runs on its own.
2. **Every new message** is stored, screened, sorted, checked by code, and acted on: filed in the library, added to a deadline's evidence, or kept as a detail.
3. **Alerts** go out at once only when something can't wait: a deadline in the next 7 days that's new, changed or disputed.
4. **Briefs** go out on a clock: the morning (today's classes and what's due), before each class (what to bring and hand in, where the notes are), and Friday evening (the week ahead).

## 4. When people disagree

The rep says Thursday, and a classmate who was in class says the lecturer moved it to Friday. Homing weighs evidence, not rank:

1. **How each person would know:** heard it first-hand, passing it on, or holding a document.
2. **When it was said:** a newer statement may be a real change.
3. **Who backs it:** others agreeing, the rep confirming or correcting.
4. **Whether there's a document:** a photo of the assignment sheet beats memory.
5. **What being wrong costs:** a day early costs nothing, a day late costs marks.

While it's unsettled, Homing plans for the earlier believable date and says plainly what's settled and what isn't. A claim that means less work ("cancelled", "extended") needs more proof than one that means more. The rules are in [05-verification.md](05-verification.md#evidence-rules). The decision is [ADR 0005](adr/0005-evidence-over-rank.md).

## 5. Who it's for

University students whose courses run on WhatsApp and Telegram groups, starting with Isreal's own class at a Nigerian university. They have many groups, a class rep who relays most notices, and notes shared in whichever group someone happens to be in.

## 6. Why it fits the hackathon

| Criterion | Weight | What we show |
|---|---|---|
| Autonomy | 30% | After one setup message, every step runs without a human: sorting, filing, weighing claims, alerting and briefing. The trace shows each step. |
| Usefulness | 25% | A job students really would hand over, measured on real class chats. |
| Reliability | 20% | Code checks every quote and date. Conflicts are shown, not guessed. The Trap Pack results are committed, including failures. |
| Engineering | 15% | One small process, SQLite, any OpenAI-style model, small modules, typed records, tests. A stranger runs it in under 15 minutes. |
| Demo | 10% | One unattended run, from a message in a Telegram group to the brief arriving. Then the kill switch. |
| Safety bonus | +4 | Guardrails in code, a live view, a kill switch, an audit trail. All four, see [SAFETY.md](../SAFETY.md). |

The track asks for an agent that keeps sources, notes and deadlines in order. This is that, one to one.

## 7. Data plan

| Use | Source |
|---|---|
| Building and testing on real messages | Isreal's WhatsApp exports, kept outside the repo. Names and numbers are masked before anything goes to a model. |
| The live run and the demo | A Telegram test group where everyone has agreed to take part. |
| Judges and the Trap Pack | A drop folder (emails, web pages, PDFs, transcripts) and a made-up class. |
| What we have | Four groups: announcements, the class group, CS with Maths, CS with Engineering. 32,333 messages in the store (counting system lines). CS with Econs is too quiet to be worth exporting. |
| What we couldn't get | The official group, which has chat privacy on. We don't export or copy it. But official news reaches Homing anyway, through the groups that do allow it: the announcements group (one poster), the rep posting in the class group, and classmates relaying it ("as posted on the official group"). Setup treats those as the official voice ([03](03-agent-loop.md#setup)). |
| The timetable | A screenshot of the student's own Classboard timetable, read by the model and confirmed by the student. If image reading fails, the student types it in once. Classboard itself is never scraped. |

## 8. Scope

**In (P0):** reading exports, Telegram and the drop folder; setup; sorting; the library; deadlines with evidence and a calendar file; alerts and the three briefs; the four safety pieces; mock mode and a 15-minute judge setup.

**Extras, only after the cut line (Sun 29 Nov, 18:00 UTC, hour 48):**
1. Reading photos of notices, the first candidate, since a quarter of announcements were media.
2. Answering the student's questions.
3. Voice notes.

**Out:** a web app, WhatsApp bots or unofficial WhatsApp clients, posting in any group, anything that spends money.

## 9. The demo (3 minutes)

1. **The problem, 20 s:** the real numbers, and a muted group with 400 unread messages.
2. **Setup, 30 s:** a semester of chats goes in, and Homing works out the courses, the rep and the timetable, then asks one question.
3. **The run, 90 s, nobody touching the keyboard:** a classmate posts in the Telegram group that the CSC 505 assignment moved to Friday. Homing weighs it against the rep's Thursday, marks it disputed, keeps Thursday, and alerts the student with both quotes. The fast clock reaches the evening before class, and the brief arrives.
4. **The trace and the kill switch, 30 s:** the live view, then `/stop` cancelling a run mid-step.
5. **Close, 10 s.**

## 10. Odds and the case against

- **Real odds:** about 30 to 100 entries (estimated from the organiser's past events, about 30 projects each). Three cash places, plus Best Kill Switch and three Near Miss write-ups. An average entry has roughly a 3 to 10% chance of a top-three place.
- **What we haven't checked:** the other entries and past winners. Neither is public.
- **Most likely reasons we lose:**
  1. It looks like a chat summariser unless the demo shows it acting.
  2. It looks plain next to voice, browser or robotics agents.
  3. Solo against teams of up to four.
  4. Our real data lacks the official group.
  5. Chat privacy may block the most important group for real users too.
- **Bias:** Claude helped design this and leans optimistic. Test the pitch on a fresh session or a real person before submitting.

## 11. Rules to come back to

1. **Narrow and finished beats broad and half-done.** The rubric says so.
2. **The trace wins.** Never claim in the README what the trace doesn't show.
3. **Models propose, code decides** ([ADR 0003](adr/0003-proof-rule.md)).
4. **Respect the platforms and the people** ([ADR 0004](adr/0004-platform-rules.md)). Only the student is ever messaged.
5. **Rough path first.** The whole loop must exist on real data before any part gets deep.
6. **Judge each change of direction by fixed criteria** (this plan, the rubric, the data), not by where the conversation has drifted.

## 12. Change log

| Date | Change |
|---|---|
| 26 Nov | Entered on the Research & Study track for the prize money. |
| 27 Nov | The core moved from venue changes to keeping each course in order (Classboard already holds venues). Name kept as Homing. Build started 19:21 UTC. |
| 27 Nov | Models: Meta's API with leftover credit, through any OpenAI-style endpoint ([ADR 0002](adr/0002-model-access.md)). |
| 28 Nov | Re-planned: Isreal has class Monday, so finish and submit by **Sunday 29 Nov, 21:00 Lagos**. Bímpé (a classmate's WhatsApp birthday bot) shows classes accept a bot in the group, but it most likely uses an unofficial client. That's against WhatsApp's terms, so it stays out of the entry. It's evidence for after the hackathon only. |
| 28 Nov | S6 setup and S7 live Telegram done. Live test on @homing_agent_bot: alerts, /status and /stop all worked. It found a real rule bug: an unbacked later date settled over a weak earlier one. Fixed, so "plan for the earliest date" now always holds unless the rep, the official channel or a document backs the later date. |
| 28 Nov | S3–S5 done; CP1 met at 10:00 UTC. 45 real days replayed: 3,506 messages sorted, 58 claims, 16 deadlines, about 700k tokens. No real disputes in that window, so the dispute logic is proven only on the made-up story. Grouping fixed after the real data showed four logbook tasks merged into one. |
| 28 Nov | Eval E1: Spark sorts (0 of 14 deadlines missed); Ember failed the pass mark (3 missed). Claude graded it because there was no time. Both models read the Classboard timetable perfectly. Masking gap found (names in text, matric numbers); it's fixed in S3. |
| 28 Nov | The class group exported (21,637 messages). The keyword count now shows deadline or change messages in every recent week. When the official group is missing, its news is taken from the announcements group, the rep's posts and relayed messages. The timetable comes from a Classboard screenshot. |
| 28 Nov | Docs set up in the Homing Python pattern. Architecture fixed ([01](01-architecture.md)). Weekdays corrected: 30 Nov is a Monday. The build slices are in [10](10-build-slices.md). |
