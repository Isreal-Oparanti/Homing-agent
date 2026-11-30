# Homing: what we're building (v2)

_AgentWare 2026 · Research & Study track · solo_
_Kickoff Fri 27 Nov 18:00 UTC. Code freeze and submission: **Mon 30 Nov, 18:00 UTC** (19:00 Lagos). Feature freeze: **Sun 29 Nov, 18:00 UTC**. Isreal records the video and submits. We aim to submit by Mon 16:00 UTC._

This is the one document that says what we're building and why. When we're stuck, tired or drifting, we come back here before changing anything. Changes are made on purpose and recorded in the log at the bottom.

This file is for us. The README, AGENT.md, SAFETY.md and the video come from this file, not the other way round.

**v2 (Sat 28 Nov, afternoon) replaces v1.** It changed because of evidence, not because the conversation drifted:
1. **The track text, re-read.** Its example run says the agent "downloads it, checks it against what you hold, files it with notes and adds it to Friday's reading brief". v1 downloaded and filed, but it never read, compared, noted or briefed. That's the "study" half of Research & Study, and it was missing.
2. **Our own data.** In 45 real days there were 47 deadline or test messages and 10 changes, but **no real disputes**, while files were shared constantly. Getting ready for tests and classes is the frequent, valuable job. Settling disputes is one step inside it, not the headline.
3. **The rubric.** Autonomy (30%) asks "whether it plans, checks and finishes on its own". v1 checked and finished, but it didn't plan.
4. **The field** ([section 7](#7-the-field)). About 30 visible entries are on our track, and most watch arXiv, doing the example run word for word. None works from class chats. So the example run is table stakes, and our difference is the source and the judgment.
5. **How classes really work** (Isreal): several reps, and a few classmates whose word people trust because they're usually right, though not always.

---

## 1. The one job

**Never miss what matters in your class groups: the right update, checked at the source, at the moment you need it.** _(Reframed on 29 Nov; see the change log.)_

The problem isn't reading chats. The few messages that matter (a venue move, a class not holding, a test date, an assignment's details) come at random times, from people who may be wrong, with the context somewhere else. Homing tells the student at the right time, says who said it and whether the source backs it, and brings the context: for tests and assignments, a study kit it puts together on its own.

The track's example run, and Homing's version of it:

| The track's example run | Homing's version |
|---|---|
| A paper on your topic is published | Notes, slides or past questions are dropped in any class group |
| The agent downloads it | Homing downloads the file |
| …checks it against what you hold | It reads it and compares it with your library. Is it new, a newer version of something you have (and which pages changed), or a repeat? Which topics does it cover? |
| …files it with notes | It files the file under its course with its own notes: what it covers page by page, the key terms, and what the lecturer stressed |
| …and adds it to Friday's reading brief | It puts it in the reading brief before your next class or test, with the pages to read |

On top of that, **for every test, exam and assignment, Homing opens a case and plans on its own** until you're ready ([section 4](#4-what-an-agent-that-plans-means)).

## 2. The problem

Group chats have become the place where university courses actually run, but they're built for conversation, not for keeping track. Everything a student needs to pass a course arrives as one message among hundreds: the deadline, what the test covers, the lecture notes. It lands in whichever group someone happened to post it in, and within hours it's out of sight.

**The worst moment is the week before a test.** What does it cover? Where are the notes for chapter 4? What did the lecturer say "will definitely come out"? Who has the past questions? Every answer is somewhere in the chats, said by different people, some right and some wrong. So students either read everything, which takes hours, or mute the groups and walk in under-prepared.

Nothing does this for them:
- A timetable app knows when classes are, not what's due.
- Chat search only finds words you already know to look for, and it can't see inside PDFs.
- A summary tells you what was said, not what to do or where the notes went.

**Evidence from Isreal's own class groups** (four WhatsApp exports, without media, May 2025 to 28 Nov 2026):

| Finding | Detail |
|---|---|
| A lot to read | 31,759 messages in four groups. The class group alone has 21,637 messages from 232 people, about 40 a day. |
| Very little of it matters | About 1 in 115 messages mentions a deadline word next to a day or date. It's 1 in 186 in the class group, and 1 in 9 in the announcements group. |
| It happens every week | Every one of the last 9 active weeks (Oct–Nov 2026) had deadline or change messages, 2 to 9 a week. Over the whole period, 59 of 80 active weeks did. |
| Files everywhere, readable nowhere | About 5,250 files and media were shared. Chat search can't see inside any of them. |
| Tests are common, disputes are rare | The model sorted 45 recent days: 47 deadline or test messages, 10 changes, no real disputes. |
| Notices often arrive as pictures | 29 of 111 announcement messages were media. |
| Official news travels through other groups | 50 messages mention the official group. The person who posts in the announcements group is also the top poster of deadline messages in the class group. |
| The official group itself is locked | It has chat privacy on, so it can't be exported. |

The counts come from `homing stats` and a keyword count over the whole period. The sorted row is the model's labels over 45 days ([step 07](steps/07-deadlines.md)).

## 3. Who it's for

University students whose courses run on WhatsApp and Telegram groups, starting with Isreal's own class at a Nigerian university. They have:
- many groups;
- several class reps who relay most notices;
- a few classmates whose word people trust;
- notes shared in whichever group someone happens to be in.

The week before a test is when they need help most.

## 4. What "an agent that plans" means

There are two ways to build this, and the difference is the heart of v2:

| | A pipeline (Homing v1) | A planning agent (Homing v2) |
|---|---|---|
| It's given | a message | **a goal**: "Isreal walks into the CSC 505 test on Thursday prepared" |
| Its steps | the same fixed steps for every message | **it works out the steps** for this goal |
| Its tools | called in a fixed order | **it chooses the next tool** based on what it has found so far |
| When something's missing | it carries on | **it goes looking**, or changes the plan |
| When the facts change | it updates one record | **it re-plans**: moves the revision sessions, rebuilds the kit |
| It's done | when the steps run out | **when the goal is met**, or when it can say exactly what's blocking it |

**An example: the CSC 505 test.** This is the kind of plan Homing writes for itself, visible step by step in the case file, in `homing watch` and in the trace:

1. **Pin down the test.** Two dates are going round. Homing searches every group's history and reads the course outline in the library. Page 2 says Thursday 3 Dec, so it's settled, with the page quoted.
2. **Gather the material for chapters 1–4.**
   - The library has the Week 3–6 slides, covering chapters 1–3.
   - Chapter 4 is missing, so Homing searches the other groups. A trusted classmate shared "Ch4 notes.pdf" in Cruise on 3 Nov.
   - Homing reads it and files it with notes. If it only has the message and not the file, it asks the student for exactly that file.
3. **Collect the hints.**
   - The lecturer said "process scheduling will definitely come out" (relayed by a rep on 2 Nov).
   - The format is a CBT with 40 questions in 45 minutes.
4. **Find past questions.** The 2024 paper is in the library, and questions 2, 5 and 7 match chapters 2–4.
5. **Write the study kit:**
   - what's on the test;
   - exactly which pages to read;
   - the lecturer's hints, with quotes;
   - the matching past questions;
   - what's still missing.
6. **Plan the revision.** Four sessions fit in free time, Monday to Wednesday: not during classes and not late at night. Each one comes with its pages, and each is on the calendar, with a nudge when it starts.
7. **Keep it current.** On Tuesday the test moves to Friday. Homing re-plans, adds a Thursday session, updates the kit, and tells you in one line.

## 5. How it works

1. **Setup, once** (built). The student adds the bot to their groups (Telegram), or drops in WhatsApp exports, plus an optional screenshot of their timetable. Homing reads the history and works out the courses, the official group, the reps and the timetable. It sends one message with its guesses and the few questions it can't answer, then runs on its own.
2. **Every new message** (built) is stored, screened, sorted, checked by code and acted on. It's filed in the library, added to a deadline's evidence, or kept as a detail.
3. **Every new file** (new) is read page by page (PDF, PowerPoint, Word) and indexed for search. It's checked against what you hold, then filed with notes. The model writes the notes (topics with page ranges, key terms). Code checks that every note quotes text really on that page.
4. **Every test, exam or assignment opens a case** (new). A case has a goal, a plan, a log and outputs. The **planner** (the model) writes the plan and chooses each next step. **Tools** do the work. **Code checks** every result.
5. **Alerts** (built) go out at once only when something can't wait.
6. **Briefs** (built, extended) go out on a clock:
   - the morning;
   - before each class, now with what to read;
   - Friday's reading brief: the week ahead, what's new in the library, and what to read before each test.

**Tools the planner can use:**

| Tool | Kind | Limit, enforced in code |
|---|---|---|
| `search_messages` · `search_library` · `read_pages` | research, read-only | none needed |
| `get_facts` (a deadline, the timetable, who's who) | research, read-only | none needed |
| `add_evidence` | changes a deadline's evidence | the quote must be found in the cited message or page |
| `write_kit` | writes a file | only inside `library/<course>/kits/` |
| `plan_sessions` | writes calendar events | only in free time before the due date; code places the times |
| `tell_student` | sends a message | only the student, and alerts are capped |

**Limits on every case:**
- a step limit and a token budget;
- every fact cites a message or a page that code has found;
- dates are read by code;
- the kill switch cancels a case mid-step, with pending tool calls cancelled, not finished;
- every step is in the trace.

## 6. Who to believe

The rep says Thursday, and a classmate who was in class says the lecturer moved it to Friday. Homing weighs evidence, not rank:

1. **How each person would know:** heard it first-hand, passing it on, or holding a document.
2. **When it was said:** a newer statement may be a real change.
3. **Who backs it:** others agreeing, a rep confirming or correcting.
4. **Whether there's a document:** a photo of the assignment sheet, or a page of the course outline, beats memory.
5. **What being wrong costs:** a day early costs nothing, a day late costs marks.

While it's unsettled, Homing plans for the earlier believable date and says plainly what's settled and what isn't. A claim that means less work ("cancelled", "extended") needs more proof than one that means more. The rules are in [05-verification.md](05-verification.md#evidence-rules), and the decision is [ADR 0005](adr/0005-evidence-over-rank.md). In v2, a case can also go looking for evidence ([section 4](#4-what-an-agent-that-plans-means)).

Real classes add two things:
- **Several reps.** Setup finds everyone who acts like a rep: the people who post in the announcement channels, or who post official-looking notices. It asks the student once to confirm the list. Every rep counts as an official voice. The data layer already takes a list of reps, but setup and its message only name one today.
- **Classmates people trust.** Some classmates are usually right about dates, though not always. Setup asks once: "Anyone in your class whose word on dates you trust?" Their claims get a little extra weight, as one input among the five above, never an override. A trusted classmate passing on an old message still loses to a rep who was in class. Messages say who's trusted: "Kemi (trusted)".

**Not now: learned track records.** Homing could learn who's usually right by checking old claims against what happened. But in our 45 sorted real days nobody disagreed, so there's nothing to learn from yet. Building it now would mean making up data for the demo. It's on the list for after the hackathon.

## 7. The field

Counted on GitHub on Sat 28 Nov at 14:40 UTC, from the names, descriptions and READMEs of public repos:

| What we found | What it means for us |
|---|---|
| About 230 public repos created since 20 Nov mention AgentWare, and about 30 say they're on Research & Study. | The field is much bigger than the organiser's past events suggested (about 30 projects each). |
| Most Research & Study entries watch arXiv: fetch new papers, skip what you hold, write a note, file it, and write a weekly brief. That's the track's example run, word for word. | Doing the example run is table stakes, not a difference. We do it, but it isn't our headline. |
| The strong ones already have mock mode with no key, a kill switch, a live monitor, a trace, an injection screen, and notes checked against the PDF. | We need all of these just to stay in the running. |
| One revision agent (StudyPilot) turns a folder of the student's own notes and exam dates into a daily plan, flashcards and quizzes. | Revision plans alone aren't new. Flashcards and quizzes are its ground, so we leave them out. |
| None works from class group chats. No entry mentions Telegram, WhatsApp, students, courses or exams in its name or description. | **This is our difference.** |

Everyone else reads clean feeds. Homing reads the messiest source a student has, where the facts arrive as rumours from 232 people, and works out what's true before it plans. StudyPilot needs the student to gather the notes and the dates first. Homing does that gathering, which is the hard part.

So the pitch leads with:
1. **The source:** real class chats, where the notes and the dates actually arrive.
2. **The judgment:** who to believe, and what to plan for while it's unsure ("early costs nothing; late costs marks"). That's the kind of thing the 3rd-place award means by "one decision nobody else made".
3. **The planning:** from a test announcement to a study kit and revision sessions, on its own.

What we didn't check: private repos, entries started later, and past winners (none are published).

## 8. Not "just a Telegram bot"

- **Judges won't see a Telegram bot.** The brief says they clone the repo, set it up from the README in under 15 minutes, watch the demo, and read the trace. They'll run the demo class in the terminal. Telegram appears only in the video, as the place the student's messages land.
- **The README's first screen shows a case,** not a chat screenshot: the plan Homing wrote, the steps it took, and the study kit it produced.
- **The video opens on `homing watch`,** showing the plan and each tool call. The study kit is a real document.
- **The trace shows every planner step, tool call and check.** The brief says "if the README claims more than the trace shows, the trace wins", so the README claims only what the trace shows.

## 9. Fit with the track, the rubric and the prizes

| Criterion | Weight | What v2 shows |
|---|---|---|
| Autonomy | 30% | A goal in. A plan written and carried out by the agent, and re-planning when the facts change. No human anywhere in the case. |
| Usefulness | 25% | The week before a test, done for you, from your real chats and files. One narrow job, done fully. |
| Reliability | 20% | Every fact, note and kit line cites a message or page that code found. The Trap Pack results are committed, with 0 of 20 canaries leaked. Failures retry. A case that can't finish says exactly what's blocking it, instead of carrying on. |
| Engineering | 15% | Small modules. Tools with scoped permissions. A planner bounded by steps and budget. Any OpenAI-style model. 135+ tests. |
| Demo | 10% | One unattended case, from a single message in a group to a study kit and a plan. Then a re-plan, then the kill switch. |
| Safety bonus | +4 | All four built: guardrails in code, the live view, the kill switch, the audit trail. |

What the places reward, in the brief's words:
- **1st place:** "The agent we would actually leave running. Most autonomy, cleanest failures, real job done." For us, that's cases that finish or say what's blocking them, retries, the kill switch, and real chats.
- **3rd place:** "one decision nobody else made". For us, that's weighing classmates' claims by evidence, and planning for the earliest believable date.

Track fit: the track wants an agent that "watches the sources you care about and keeps your library, notes and deadlines in order". Homing covers the sources, the library, the notes and the deadlines, plus the reading brief from the example run.

## 10. Scope, build order and cut lines

Each layer is finished before the next starts: working on the demo class, with tests and a step doc. Within a layer, the rough path comes first. A layer that can't be finished is **cut, not half-shipped**.

| Layer | What | Why it moves the needle | Priority |
|---|---|---|---|
| 0 | Built: watching, sorting, checks, deadlines, the library, briefs, live Telegram, the Trap Pack, the four safety pieces, readable messages | The trusted base | done |
| 1 | **Reading:** text by page for PDF, PowerPoint and Word; a search index over messages and pages; checking against what you hold (new, a newer version and which pages changed, or a repeat); notes on every file, checked by code | The track's own example run. Every rival has it, so without it we look off-track. It's also the base for cases. | must |
| 2 | **Cases:** the planner, the tools, the case file, the study kit | Autonomy (it plans), the study half, and the core of the demo | must |
| 3 | **Who to believe:** all the reps (small), then the classmates the student trusts (small) | Real classes; our judgment is the difference | must for reps, should for trusted |
| 4 | ~~**Revision in free time:** sessions placed around the timetable, nudges, and re-planning when the date moves~~ **Cut on 28 Nov**, see the change log. A countdown nudge in the morning brief only if time is left. | Planning over time. Re-planning uses our change logic. | cut |
| 5 | **Judgeable:** the demo class with made-up chats and documents, mock mode with no key, the README, a fresh-clone test | Judges run it in under 15 minutes, and every serious rival makes that easy | must |

**Checkpoints:**
- **CP-A, Sat 28 Nov 23:00 UTC:** Layer 1 done.
- **CP-B, Sun 29 Nov 12:00 UTC:** a case runs end to end on the demo class, from a test announcement to a study kit. If it doesn't, cut the trusted classmates and Layer 4, and finish Layers 2 and 5.
- **Feature freeze, Sun 29 Nov 18:00 UTC (hour 48):** after this, only fixes, docs, the fresh-clone test and help with the video.
- **Isreal:** the video and the submission form, Sunday evening and Monday. Submit by Mon 16:00 UTC.

**After the cut line, only if everything above is done:** answering the student's questions from the search index, then reading photos of notices.

**Later, after the hackathon:** learned track records, flashcards and quizzes, voice notes, live WhatsApp capture through an Android notification listener.

**Out:** a web app (Telegram, the terminal, the calendar and documents are the interface), WhatsApp bots or unofficial WhatsApp clients, posting in any group, anything that spends money.

## 11. The demo (3 minutes)

1. **15 s:** a muted group with 400 unread messages, and the real numbers.
2. **30 s:** a test is announced in the group: "CSC 505 test next week Thursday, chapters 1 to 4". From here, nobody touches the keyboard.
3. **75 s:** `homing watch` shows Homing planning the case. It:
   - pins the date (two are going round, and the course outline's page settles it);
   - gathers chapters 1–3 from the library;
   - finds the chapter 4 notes in another group and reads them;
   - collects the lecturer's hint and the past questions;
   - plans four sessions.

   The phone receives the study kit.
4. **30 s:** the test moves. Homing re-plans: "Moved to Friday. I've added a session on Thursday."
5. **20 s:** the kill switch, mid-case, with pending tool calls cancelled. Then the trace.
6. **10 s:** "Mute your class groups. Walk in prepared."

## 12. Odds and the case against

**The real odds:**
- **The field:** about 230 public AgentWare repos so far ([section 7](#7-the-field)). A few are test targets, and private and late repos aren't counted, so expect 250 to 400 entries by Monday. About 30 are on our track.
- **The prizes:**
  - $800, $400 and $200 for the top three overall, across all tracks;
  - Best Kill Switch, $100;
  - three Near Miss write-ups at $100 each.

  The Research & Study winner also gets $1,000 in Keenable credits, which isn't cash.
- **An average entry's chances:**
  - a top-three place: about 1% (3 of about 300);
  - Best Kill Switch: under 0.5%, since many entries build all four safety pieces;
  - a Near Miss win: depends on how many are written. If 30 to 80, it's about 4 to 10%.
- **Homing's chances:** can't be measured. A guess, if v2 is finished and strong: about 2 to 6% for a top-three place. Rankings are close (the brief says so), so finishing and the safety bonus matter.

**The most likely reasons we lose:**
1. **The field is big and polished.** Rivals already ship mock mode, kill switches, monitors, traces and checked notes. Those don't set us apart; they only keep us in the running.
2. **It's a bigger scope.** A half-done case agent would hurt more than v1's finished pipeline. Answer: layers, checkpoints, and cut, not half-ship.
3. **The model is slow** (about 20 s a call), so a real case takes minutes. Answer:
   - cases run in the background;
   - the demo uses a fast clock;
   - mock mode replays recorded answers, labelled as a replay.
4. **Our real exports have no files in them.** Reading is proven on Isreal's four real course files and the made-up class's documents.
5. **Model-written notes can be wrong.** Answer: every note and kit line cites a page whose text code has checked.
6. **Solo against teams of up to four.**
7. **Our real data lacks the official group,** and chat privacy may block the most important group for real users too.
8. **The Meta credit balance is unknown.** Answer: a token budget per case, and the cache.
9. **A "Telegram bot" first impression** from the README or the video. Answer: [section 8](#8-not-just-a-telegram-bot).

**Bias:** the AI coding assistant that helped Isreal design and build this leans optimistic. Before submitting, have a classmate or a fresh session watch the video cold and say what they think Homing does.

**Best cash odds per hour:** the Near Miss write-up ([section 15](#15-after-submission-the-near-miss-write-up)).

## 13. Rules to come back to

1. **One job: get the student ready.** Anything that doesn't serve it waits.
2. **Narrow and finished beats broad and half-done.** The rubric says so.
3. **The trace wins.** Never claim in the README what the trace doesn't show.
4. **Models propose, code decides** ([ADR 0003](adr/0003-proof-rule.md)). Every fact cites a message or a page.
5. **Respect the platforms and the people** ([ADR 0004](adr/0004-platform-rules.md)). Only the student is ever messaged. Who the student trusts stays inside their own agent.
6. **Rough path first.** A layer's whole path works on the demo class before any part of it gets deep.
7. **Judge each change of direction by fixed criteria** (this plan, the rubric, the data, the field), not by where the conversation has drifted.

## 14. Data plan

| Use | Source |
|---|---|
| Building and testing on real messages | Isreal's WhatsApp exports, kept outside the repo. Names and numbers are masked before anything goes to a model. |
| Reading real files | Isreal's four course files for this semester ([step 06](steps/06-library.md)), kept outside the repo. |
| The live run | A Telegram test group where everyone has agreed to take part. |
| Judges, the demo and the Trap Pack | A made-up class with made-up chats and documents, the drop folder, and mock mode. |
| What we have | Four groups: announcements, the class group, CS with Maths, CS with Engineering. 32,333 messages in the store (counting system lines). CS with Econs is too quiet to be worth exporting. |
| What we couldn't get | The official group, which has chat privacy on. We don't export or copy it. But official news reaches Homing anyway, through the groups that do allow it: the announcements group (one poster), the reps posting in the class group, and classmates relaying it ("as posted on the official group"). Setup treats those as the official voice ([03](03-agent-loop.md#setup)). |
| The timetable | A screenshot of the student's own Classboard timetable, read by the model and confirmed by the student. If image reading fails, the student types it in once. Classboard itself is never scraped. |

## 15. After submission: the Near Miss write-up

The Near Miss is optional and doesn't affect the main score. It's a public write-up about the build, tagged to Hackathon Raptors and judged on insight. It's due **7 Dec, 18:00 UTC**. Three write-ups win $100 each, and it's open to every builder, so it's likely our best cash odds per hour.

Real near misses we already have, all in the docs and traces:
1. **The live test.** An unbacked later date settled over a weak earlier one, so Homing would have told a student "Friday" when the safe plan was Sunday. The live run found it, and the rule is now written down and tested.
2. **The masking gap.** Classmates' names inside messages, and matric numbers, would have reached the model provider. Eval E1 caught it before any full run.
3. **Trap 12** failed in Trap Pack run 1 and held after the fix. The results are committed, failure included.
4. **The feature we cut because it couldn't be made safe:** a WhatsApp bot. A classmate's birthday bot shows classes would welcome one, but unofficial clients break WhatsApp's terms.
5. **The headline the data took away:** disputes. In 45 real days there were none, so v2 plans for tests instead.

## 16. Change log

| Date | Change |
|---|---|
| 26 Nov | Entered on the Research & Study track for the prize money. |
| 27 Nov | The core moved from venue changes to keeping each course in order (Classboard already holds venues). Name kept as Homing. Build started 19:21 UTC. |
| 27 Nov | Models: Meta's API with leftover credit, through any OpenAI-style endpoint ([ADR 0002](adr/0002-model-access.md)). |
| 28 Nov | Re-planned: Isreal has class Monday, so finish and submit by **Sunday 29 Nov, 21:00 Lagos**. Bímpé (a classmate's WhatsApp birthday bot) shows classes accept a bot in the group, but it most likely uses an unofficial client. That's against WhatsApp's terms, so it stays out of the entry. It's evidence for after the hackathon only. |
| 28 Nov | S6 setup and S7 live Telegram done. Live test on @homing_agent_bot: alerts, /status and /stop all worked. It found a real rule bug: an unbacked later date settled over a weak earlier one. Fixed, so "plan for the earliest date" now always holds unless the rep, the official channel or a document backs the later date. |
| 28 Nov | S3–S5 done; CP1 met at 10:00 UTC. 45 real days replayed: 3,506 messages sorted, 58 claims, 16 deadlines, about 700k tokens. No real disputes in that window, so the dispute logic is proven only on the made-up story. Grouping fixed after the real data showed four logbook tasks merged into one. |
| 28 Nov | Eval E1: Spark sorts (0 of 14 deadlines missed); Ember failed the pass mark (3 missed). The coding assistant graded it because there was no time. Both models read the Classboard timetable perfectly. Masking gap found (names in text, matric numbers); it's fixed in S3. |
| 28 Nov | The class group exported (21,637 messages). The keyword count now shows deadline or change messages in every recent week. When the official group is missing, its news is taken from the announcements group, the rep's posts and relayed messages. The timetable comes from a Classboard screenshot. |
| 28 Nov | Docs set up in the Homing Python pattern. Architecture fixed ([01](01-architecture.md)). Weekdays corrected: 30 Nov is a Monday. The build slices are in [10](10-build-slices.md). |
| 28 Nov | S8 briefs and S9 drop folder done, with Trap Pack results committed (0 of 20 canaries leaked). The review pass (step 12) and S10 live view done. Messages rewritten to be short, friendly and bold where it matters (step 14). |
| 28 Nov | **v2.** One job: get the student ready for every class and test. The track's example run is done in full (read, check against what you hold, file with notes, reading brief), and readiness cases make the agent plan. Several reps, and trusted classmates named once. Disputes become a step inside a case, not the headline. Built in layers: cut, not half-ship. |
| 28 Nov | Field check on GitHub, 14:40 UTC. About 230 public AgentWare repos, about 30 on our track, mostly arXiv watchers; none works from class chats. The pitch leads with the source and the judgment. Flashcards, quizzes and learned track records are left out. The real odds are revised down: about 1% for an average entry's top-three place. |
| 28 Nov | Re-planned: Isreal said not to worry about Sunday 21:00 Lagos, and to leave time for the video and the form. Feature freeze Sun 29 Nov 18:00 UTC; aim to submit by Mon 16:00 UTC. |
| 28 Nov | Layers 1–3 done (steps 15–17). **Layer 4 cut.** Isreal asked whether booked revision sessions really help a student. They mostly don't: students rarely keep sessions an app books (an assumption, not measured). The rival StudyPilot already does revision plans better. And a case already re-plans and updates the kit when the test moves. The time goes to Layer 5, which judges need to run Homing at all. A countdown nudge in the morning brief ("test in 3 days; not read yet: …") is the small, useful part, if time is left. |
| 29 Nov | **Framing corrected by Isreal.** The problem was never "university courses" or reading chats being hard. It's never missing a crucial update (venue, time, a class not holding, tests, assignments), getting it at the right time, and getting it checked at the source with its context, instead of scrolling back and asking around yourself. The README, AGENT.md and the pitch now say so: *Never miss what matters in your class groups. The right update, checked at the source, at the moment you need it.* The study kit is the context for tests and assignments. Checking this found that class updates were labelled but never told to the student; they are now ([step 19](steps/19-class-updates.md)). |
