# Build plan

Code freeze is **Sunday 30 November, 18:00 UTC** (19:00 in Lagos). The target is to submit by 16:00 UTC, which leaves two hours spare.

## Done: Thursday 27 November, evening

- Repo, licence, and first drafts of README, AGENT.md and SAFETY.md.
- WhatsApp reader: Android and iPhone formats, given as `.txt`, `.zip` or a folder.
- `homing stats`: counts messages, documents and course codes, with no names or text.
- Helpers that mask names and numbers.
- 18 tests, all passing.

## Friday 28 November: the core, on real data

1. **Count the real exports.** Run `homing stats` on the class groups and put the numbers in the README. Check the pass mark set on 26 November: at least one real deadline or change a week. If it fails, stop and rethink before building more.
2. **Sort each message.** The model, with JSON-schema output, labels every message: notes or other material, a deadline, a change, a useful detail, or noise. It also gives the course code and the exact words that support the label.
3. **Guards.** Code checks the quote word for word, parses the dates, allows only one recipient, and keeps file writes inside the library.
4. **Library.** A folder for each course. The same file is kept once, and a newer version replaces the old one.
5. **Deadlines.** Each claim is kept with its evidence and marked settled or disputed. The output is a calendar file (`.ics`).
6. **Audit trail.** A JSONL trace from the very first run.

## Saturday 29 November: running by itself

1. **Setup.** It works out the courses, the official group, the rep and the timetable, and asks you once.
2. **Telegram.** The bot reads a test group live, sends briefs only to you, and stops on `/stop`.
3. **Briefs.** Morning, before each class, and Friday, on a clock that can run fast for the demo.
4. **Drop folder and Trap Pack.** It reads emails, web pages, PDFs and transcripts. Then run the Trap Pack and save the results.
5. **Kill switch and live view.**

**Cut line: Saturday 18:00 UTC, hour 48.** Anything not working by then comes out of the demo and goes in the README as a limit. Extras come only if everything above works: answering questions, voice notes, reading photos of notices, and personal saves.

## Sunday 30 November: make it judgeable

1. **Made-up demo class.** A semester of invented chats, committed as the mock mode, so judges never need real data.
2. **Fresh-clone test.** Time a setup from the README on a clean copy. It must take under 15 minutes.
3. **Commit the evidence:** traces and Trap Pack results.
4. **Demo video, 3 minutes at most.** One unattended run: a new message in the Telegram group, the agent deciding, and the brief arriving. Then show the kill switch.
5. **Final README** with the real numbers and what a test run costs. Submit by 16:00 UTC.

## Waiting on you

- **Exports of the class groups:** the official group and the groups where notes get shared. Choose "Include media" for the notes groups, and save everything outside this repo.
- ~~A model key.~~ Done: Homing uses the Meta API key left over from the Meta hackathon, copied into `.env`. It was checked on 27 November: `muse-ember-1.0` and `muse-spark-1.3` both answer. Meta shows no balance, so we watch the token counts.
- **A Telegram bot** made with @BotFather, and a test group where everyone has agreed to take part (second accounts are fine).
- **Making the GitHub repo public** before you submit.
- **Which model sorts.** Ember sorts by default. On Friday we compare it with Spark on 200 real messages, and you pick based on how often each gets a label wrong.

## Judges and the model key

Judges are unlikely to have a Meta key, and the rules say never to ask for theirs. So Homing must run three ways:
1. with any OpenAI-style key the judge already has;
2. with a free local model through Ollama;
3. in mock mode, replaying a recorded trace of the made-up class, so it costs nothing.
