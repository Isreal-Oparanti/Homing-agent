# Step 15: Reading: every file read, checked against what you hold, and filed with notes

Layer 1 of [plan v2](../PLAN.md#10-scope-build-order-and-cut-lines). The track's own example run says the agent "downloads it, checks it against what you hold, files it with notes and adds it to Friday's reading brief". Until now Homing downloaded and filed, but never looked inside a file. Now it does all four steps.

**What works now:**
- **Every filed file is read, page by page** (`reading/pages.py`): PDF pages, PowerPoint slides in the deck's order with speaker notes, Word pages, and plain text in parts.
- **It's checked against what you hold** (`tools/library.py`, `reading/compare.py`). Each file is one of:
  - a repeat: the same bytes, or the same words in a re-saved file;
  - a newer version: found by a version word in the name, or because most pages are word for word the same. It records which pages changed;
  - new.
- **It's filed with notes** (`reading/notes.py`). The model proposes topics with their pages, key terms, and the lines the file marks as important. Code keeps only what's really in the file. The notes are saved and filed next to the file as `<file>.notes.md`.
- **It's added to the briefs.** The morning and before-class briefs, and **Friday's reading brief**, say what each new file covers ("44 slides on …") and what changed in a new version.
- **Search inside everything** (`homing search`): every page of every file and every message, best match first, in under a second.
- **Commands:**
  - `homing library add FILE… [--notes]`;
  - `homing library read [--notes]`, for files filed before this step;
  - `homing library show NAME` and `homing library list`;
  - `homing search WORDS… [--in files|groups] [--mask]`.
- In live runs, a new file gets its notes in the background, so polling never waits on the model, and `/stop` cancels a notes call mid-step.

**Tested for real (Sat 28 Nov):**

| Check | Result |
|---|---|
| Migration 4 on Isreal's real store | 31,762 of 32,336 messages indexed (system lines aren't), in about a second. A backup was taken first. |
| Reading the four real course files | The CPE 517 handout: 15 pages. The TPD 501 past questions (Word): 4 pages, from Word's own page breaks. The TPD 501 note (PowerPoint): 44 slides. The compound-interest tables: 32 pages. No page flagged. |
| Search | "compound interest" found slides 24–25 of the TPD 501 note and page 1 of the tables. "logbook" found real class messages across two groups. Both under a second. |
| Real notes, `muse-spark-1.3` | 5 calls, about 41k tokens, 66 s for all four files. |
| What the checks kept | The three teaching files kept every proposal: 11, 12 and 14 topics, each with a quote found on its page. The tables, which are almost all numbers, had 9 proposals thrown away: 5 topics whose names weren't on their pages, and 4 terms that weren't in the file. |

155 tests pass, 20 of them new (`tests/test_reading.py`).

---

## Part 1: Reading the file, without trusting it

A file from a class group is someone else's file, so `reading/pages.py` reads it the way you'd open a parcel from a stranger:
- **Office files are zip archives, so zip bombs are refused.** If a file unpacks to over 200 MB, or any part of it is packed over 200 times smaller than it really is, it isn't read.
- **XML with a DOCTYPE or an entity is refused.** Real Office files never need them. Refusing them blocks the "billion laughs" trick and external entities.
- **Only the parts with text are opened,** and macros are never touched.
- **Every page is screened** for text aimed at an AI. Flagged pages are listed, and the notes step never sends them to the model.
- **It's capped.** Files over 25 MB are filed but not read, and reading stops at 300 pages.

When a file can't be read, the student gets the reason in plain words, not an error: "old Word format; save it as .docx and send it again", or "no text inside; it may be a scan".

The page numbers matter. PowerPoint slides follow the order in `presentation.xml`, not the numbers in the file names, because a reordered deck keeps its old names. Word pages come from the page breaks Word recorded when the document was last saved. That's how the real past-questions file came out as 4 pages, the same as the student sees.

> **Principle: number things the way the student sees them.** "Read slides 24–27" is only useful if slide 24 is the one on their screen.

## Part 2: Checking against what you hold

Before v2, the library compared names and bytes. Now it also compares the words:

| What arrives | What Homing says |
|---|---|
| The same bytes as a file you hold | a repeat, posted N times |
| The same words, different bytes (re-saved, re-exported, forwarded through another app) | a repeat, "same words, different file" |
| A version word in the name ("v2", "corrected"), or most pages word for word the same as a file in the course | a newer version, plus what changed: "slide 2 changed, slide 5 added" |
| None of these | new |

Pages are compared by a fingerprint of their words, lined up in order, so "which pages changed" follows the document rather than the page numbers. If one page is inserted, the pages after it aren't all reported as changed.

Joining two files as versions is narrow on purpose. It takes at least two identical pages, and 60% of the longer file. CPE 517 Module 1 and Module 2 share a cover page, and they stay two documents. Joining wrongly would hide a file from the student, and that's the worse mistake ([step 6](06-library.md#part-2-a-new-version-is-a-matter-of-words-and-were-strict-about-which-words)).

> **Principle: compare what the student would compare.** Two files are the same if they say the same thing, whatever their names and bytes.

## Part 3: Notes, checked against the file

The model proposes; code keeps only what it can find:

| The model proposes | Kept only if |
|---|---|
| A topic, with its pages and a quote | the quote is word for word on one of the cited pages, **and** most of the topic name's words are on those pages |
| A key term | it appears in the file |
| A line marked as important ("will come out in the test") | its quote is on the page it cites |

Everything thrown away is kept in the `notes` table with its reason, and the trace's `library.notes` result lists each one. There's **no free-text summary**. The one-line description in the briefs ("44 slides on The Concept of Engineering Economy, …") is built by code from the checked topic names. So a hostile file has no field to write its own words into.

The quote check had to learn PDF habits. PDFs break words across lines with a hyphen ("effi-\ncient") and use ligatures ("ﬁ"). `verify/quotes.py` now tries, in order:
1. the words as written;
2. letters and digits only, which forgives those habits;
3. a near match, only on texts up to 6,000 characters, because it's slow on long pages.

Whatever matches, the stored quote is always the file's own words, never the model's version of them.

**Masking is different for course files.** Chats mask every run of capitalised words, because those are usually people. In a handout they're headings: "Process Scheduling", "The Concept of Engineering Economy". So for files, only matric numbers and phone-length numbers are masked. Without this change, the notes on the real TPD 501 slides would have been notes on "[name 4]".

> **Principle: give the model nothing to invent with.** Every field it fills is either checked against the source, or built by code from checked fields.

## Part 4: The reading brief

The briefs now carry what's inside each file, not just its name:

```
📎 New in your library this week
• TPD_501_Engr_Economy_Note_2026.pptx (TPD 501): 44 slides on The Concept of Engineering Economy, Constraints in Decision-Making Process and What is an Alternative?
• CSC505 Week 6 v2.pdf (CSC 505): 4 pages
   🔄 New version: page 4 changed
Notes on each are filed next to it: homing library show NAME
```

When a file has been replaced by a newer version, only the newest is listed.

**Still to do:**
- Layer 2's cases will use the search and the pages as tools: `search_messages`, `search_library` and `read_pages`.
- Photos of notices aren't read yet (a quarter of announcements were pictures).
- Tables of numbers get poor notes. The checks keep this honest, by throwing the made-up parts away, but don't fix it.
