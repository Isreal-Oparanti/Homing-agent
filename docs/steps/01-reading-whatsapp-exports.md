# Step 1: Reading WhatsApp exports, and counting what's in them

**What works now:**
- `read_export(path)` turns a WhatsApp export into `Message` records. The export can be an Android or iPhone `.txt`, a `.zip`, or an unzipped folder.
- `homing stats PATH…` counts, for each group: messages, people, days, documents, other media, media left out, deleted messages, and the course codes mentioned. It prints **no names and no message text**, so its output is safe to share.
- `privacy.py` gives each name a stable stand-in (`Person 01`) and masks phone and other long numbers.

**Tested for real:**
- 18 unit tests on made-up exports in every format.
- The self-chat export (700 messages, which matches the earlier backtest).
- Three class-group exports on 27 Nov: 10,122 messages in total. No line failed to parse.

---

## Part 1: One record for every input

Everything Homing reads, whether a WhatsApp line, a Telegram message or an email, becomes a `Message`:

```python
Message(id, source, channel, sender, sent_at, text, attachments, is_system, is_deleted, is_edited)
```

> **Principle: convert at the edge.** Each source deals with its own mess, once. Nothing after ingestion knows or cares where a message came from.

The `id` is a hash of the message's channel, time, sender and text, plus a counter for exact repeats. Reading the same export twice gives the same ids, so a replay never stores a message twice, and two runs can be compared line by line.

## Part 2: Why WhatsApp's text format is harder than it looks

The same message looks different depending on the phone:

```
Android: 27/11/2026, 09:15 - Ada Rep: CSC 505 assignment is due Thursday
iPhone:  [27/11/2026, 09:15:10] Ada Rep: CSC 505 assignment is due Thursday
US phone: 11/27/26, 9:15 AM - Ada Rep: …
```

Three traps, and how the reader handles them:

1. **Invisible characters.** iPhone wraps names and media lines in direction marks, and newer phones put a narrow no-break space before "AM". These are removed before anything is matched.
2. **Day-first or month-first?** "01/02/2026" could be either. The reader counts every date in the file and goes with the majority: a first number above 12 means day-first. If the whole file reads either way, it's day-first, as phones set to Nigerian or British English write it.

   > **Principle: decide from the whole file, not one line.** One odd line can't flip how every date is read.
3. **Messages over several lines.** Any line that doesn't start with a date belongs to the message before. A line that looks like a new message but has an impossible date ("45/45/2026") also joins the message before, instead of crashing the reader.

## Part 3: Attachments without opening them

The export says where files were. The reader records an `Attachment` for each one, with `included=True` only if the file is actually in the export.

| In the text | Means |
|---|---|
| `<Media omitted>` | Android, exported without media. The kind is unknown. |
| `CSC505 Lecture 3.pdf (file attached)` | Android, with media |
| `<attached: 00000012-CSC505 Lecture 3.pdf>` | iPhone, with media. The number prefix is dropped for display. |
| `CSC505 PQ.pdf • 12 pages document omitted` | iPhone, without media |

> **Principle: exports are untrusted.** The reader reads the chat text and checks file names, nothing more. It never extracts or opens an attachment, refuses chat files over 200 MB, and reads zips with a cap instead of trusting the size the zip claims.

## Part 4: Counting without exposing anyone

`homing stats` exists so we can quote real numbers in the README without anyone reading classmates' messages. It counts and prints only numbers and course codes. `--mask-groups` hides group names too.

The keyword count used for the pass marks on 27 Nov was a one-off script, not part of the product. Real counts come from the sorter in slice S2.
