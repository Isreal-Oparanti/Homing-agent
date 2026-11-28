# Step 6: The library: each set of notes once, under its course, newest version on top

**What works now:**
- `tools/library.py` files a document into `.homing/library/<COURSE>/`:
  - the same file posted again (even under another name) is recognised and counted, not copied again;
  - a file whose name differs only by "v2", "final", "corrected" and so on replaces the older one, which is kept but marked as replaced.
- `homing library add FILES… [--course CODE]` and `homing library list`.
- Every filing is a `tool_call` / `tool_result` in the trace, and every refusal a `guard_blocked`.

**Tested for real (28 Nov):** Isreal's four course files for this semester, each filed three times:
- the CPE 517 Module 1 handout;
- the TPD 501 Engineering Economy note;
- TPD 501 past questions from 2023;
- Appendix C compound-interest tables.

Result: **4 materials, each posted 3 times**, under CPE 517 and TPD 501. The appendix went to `Unsorted`, because its name doesn't name a course. 84 tests pass.

---

## Part 1: The same file is the same bytes

The library keys every file on its **SHA-256 hash**, not its name. "CSC509 Week 6.pdf" and "copy of slides.pdf" with the same bytes are one material, posted twice. That's exactly what happens when notes get forwarded from Cruise to the class group to the official group.

> **Principle: identify things by what they are, not what they're called.** Names change on every forward; bytes don't.

## Part 2: A new version is a matter of words, and we're strict about which words

"Notes (corrected).pdf" replaces "Notes.pdf". But "Module 2" doesn't replace "Module 1", and "PQ 2024" doesn't replace "PQ 2023". So `version_key()` only ignores version words: v2, version, final, corrected, updated, new, latest, copy, revised, edited, and "(1)". Every other difference, numbers included, means a different document.

> **Principle: when a mistake would hide something from the student, make the rule narrow.** Two documents wrongly merged means one of them disappears.

The older version is never deleted. It stays in the folder and is marked as replaced.

## Part 3: The tool guards itself

| Limit | How |
|---|---|
| Only study-material types | `.pdf`, Office files, text and images. `notes.pdf.exe` is refused. |
| At most 50 MB | checked before copying |
| Only inside the library | names are cleaned (`../../etc/passwd.pdf` → `passwd.pdf`), and the final path is checked to be inside `library/` |
| Never opened | copied and hashed only |

**Still to do:**
- When the bot sees a file posted in a Telegram group (S7), the course comes from the sorter's label for that message, so files like the appendix get the course they were posted with.
- ~~Reading inside a PDF to say *what* changed between versions.~~ Done in [step 15](15-reading.md): every file is now read, compared by its words, and filed with checked notes.
