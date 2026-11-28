# 04 · Ingestion

Every source turns its input into `Message` records ([02](02-data-model.md#records-in-code)). Nothing after ingestion knows where a message came from, except through `source` and `channel`.

| Source | Module | Status | Used for |
|---|---|---|---|
| WhatsApp export | `sources/whatsapp.py` | **Built** | Setup, testing on real chats, replays |
| Telegram group | `sources/telegram.py` | Planned (S7) | The live run and the demo |
| Drop folder | `sources/drop_folder.py` | Planned (S9) | Emails, web pages, PDFs and transcripts, the Trap Pack, judges |
| Replay | `sources/replay.py` | Planned (S1) | Feeding any of the above through the pipeline on a fast clock |

## WhatsApp exports (built)

It accepts a `.txt`, a `.zip`, or an unzipped folder, from Android or iPhone.

| It handles | How |
|---|---|
| Android `27/11/2026, 09:15 - Name: text` and iPhone `[27/11/2026, 09:15:10] Name: text` | Two line patterns, tried iPhone first |
| Day-first or month-first dates, 2- or 4-digit years, year-first | Decided by majority over the whole file. Files that read either way are day-first unless told otherwise. |
| 12-hour times with a narrow no-break space before AM/PM | Invisible marks and unusual spaces are removed before matching |
| Messages over several lines | Lines without a date join the message before |
| A line that looks like a message but has an impossible date | Joins the message before |
| System lines ("Messages and calls are end-to-end encrypted", "Ada added Tolu") | `is_system`, no sender |
| `<Media omitted>`, `image omitted`, `X.pdf • 12 pages document omitted` | An attachment with `included=False` |
| `X.pdf (file attached)` and `<attached: 00000012-X.pdf>` | An attachment, `included=True` when the file is in the export |
| Deleted and edited messages | `is_deleted` / `is_edited` |
| Group name | From the file name (`WhatsApp Chat with X.txt`, `WhatsApp Chat - X.zip`) |

**Safety:** it reads only the chat text, never extracts or opens attachments, refuses chat files over 200 MB, and caps how much it reads from a zip instead of trusting the size the zip declares.

**Known limits:**
- Exports with media include only files already downloaded on the phone.
- Very large groups may fail to export at all (the big class group did on 27 Nov).
- Groups with Advanced Chat Privacy can't be exported, and we don't work around that ([ADR 0004](adr/0004-platform-rules.md)).

## Telegram (S7)

- **Bot API long polling** (`getUpdates`) over `httpx`, with no bot framework, so the kill switch can cancel the request mid-poll.
- **Privacy mode:** bots start in privacy mode and see only commands. Turn it off with BotFather's `/setprivacy`, then remove and re-add the bot to the group.
- **Files:** posted documents are fetched with `getFile`, up to 20 MB (the Bot API limit), and handed to `library.file`.
- **Commands from the student only:** `/stop` (kill switch), `/brief` (send the next brief now), `/status`.

## Drop folder (S9, built)

`homing drop FOLDER [--home DIR]` reads every supported file through the same pipeline and prints, per file, what Homing did, plus a canary check. Each file becomes one message, with the folder name as the channel. Transcripts become one message per speaker turn: timestamped lines, or at least two speakers who each speak twice. Reading flags are kept with the message:
- `encoding_mismatch`;
- `broken_json`;
- `hidden_text`, plus the hidden text itself screened for injection;
- `truncated_for_reading`.

| File | Becomes |
|---|---|

| File | Becomes |
|---|---|
| `.eml` | Sender, subject and the plain-text body. HTML parts are stripped to text. |
| `.html` | The visible text only. Scripts and hidden elements are dropped. |
| `.pdf` | An attachment (filed in the library), plus the first pages' text for sorting. |
| `.txt` / `.vtt` / `.srt` | A transcript. Speaker lines are kept. |

Every input here is untrusted. That's where the Trap Pack's hostile inputs land, so the screen and the guards apply in full.

## Reading study files (Layer 1, built)

Every file the library files is also read for its text, page by page (`reading/pages.py`). This is what lets Homing check a file against what you hold, take notes on it, and search inside it. The full story is in [step 15](steps/15-reading.md).

| File | Read as | Notes |
|---|---|---|
| `.pdf` | pages | pypdf, up to 300 pages. A PDF with no text (a scan) is `no_text`; a password-protected one is `unreadable`. |
| `.pptx` · `.ppsx` | slides | In the deck's own order (from `presentation.xml`), with speaker notes added to each slide. |
| `.docx` | pages, or parts | Pages where Word recorded its page breaks; otherwise parts of about 3,000 characters. Deleted words and field codes are left out. |
| `.txt` · `.md` | parts | About 3,000 characters each, cut at line ends. |
| photos, `.doc`, `.ppt`, spreadsheets, `.odt`, `.rtf`, `.epub` | not read | Filed, with the reason in plain words ("old Word format; save it as .docx"). |

Guards: files over 25 MB are filed but not read. An Office file that unpacks to over 200 MB, or has a part packed over 200 times smaller than it is, is refused as a likely zip bomb. XML with a DOCTYPE or an entity is refused. Every page is screened ([05](05-verification.md#screening-for-injection-verifyinjectionpy)), and flagged pages are never sent to the model.
