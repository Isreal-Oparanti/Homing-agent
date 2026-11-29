# Step 19: Class updates, at the right time, checked at the source

On 29 Nov Isreal corrected the framing: Homing is about **never missing a crucial update, getting it at the right time, and getting it checked at the source**, more than about courses or study. The first thing on that list is a class update, like "the venue has moved" or "no lecture tomorrow". Checking the code against that list found a real gap. The sorter labelled class updates and code checked them, but **nothing told the student**: no alert, no brief.

**What works now** (`agent/class_updates.py`):
- **Every checked class update is kept** with its course (in the `details` table).
- **At the right time.** Code finds that course's next class on the timetable. If it starts within 36 hours, the student is told now. Otherwise it goes into the brief an hour before that class, at the top, because a venue change matters more than anything else an hour out. A replay of old chats never alerts about a class long gone.
- **Checked at the source.** The alert quotes the words, says who sent them ("Ada Okafor (rep)", "Kemi (trusted)"), and says plainly whether a rep or the official group stands behind it. If not: "Not from a rep or the official group yet. I'll tell you if one of them confirms it." A later message from a rep is a new alert, marked confirmed.
- **With its context.** The alert shows what was said before about that class, so the student doesn't have to scroll back.
- **A class isn't a deadline.** The sorter's prompt now separates a `change` (to a deadline) from a `class_update` (to a class session, even one that "has moved"). Code also reroutes a `change` that names no kind of work but talks about a class, lecture or venue. The first recording had turned "CPE 517 class tomorrow morning has moved to Lab 4" into "New: CPE 517 Deadline".
- `homing watch` shows each one: `CLASS  CPE 517 class update (not confirmed), next class Mon 30 Nov 08:00: alert now`.

**Tested for real (29 Nov):** the demo class now has a Sunday-evening rumour and its confirmation. In the recording with the real model, both alerts went out the night before the class: the first marked not confirmed, the second marked confirmed with the rumour shown before it. Mock mode replays it (33 of 33 answers). 181 tests pass, 5 of them new (`tests/test_class_updates.py`).

What the student gets (wording as of [step 21](21-messages-for-a-busy-student.md)):

```
🏫 CPE 517 tomorrow is in Lab 4, not Lab 2

Ada Okafor (rep) posted this in Class Chat today at 8:20pm:
  │ Yes, CPE 517 tomorrow is in Lab 4, not Lab 2
Your timetable: Mon 30 Nov, 8am (tomorrow) · Lab 2

✅ It's from the rep, so it's confirmed.

Said before about this class:
• "CPE 517 class tomorrow morning has moved to Lab 4" (Tolu Martins)
```

## The timetable is a source too (Isreal's live test, 29 Nov)

In the first live test, Isreal posted "Your CSC 505 class is tomorrow at 10am". Homing alerted, and said "not from a rep yet, I'll tell you if one confirms it". That was wrong twice over:
- **It isn't news.** The message only repeats the timetable.
- **The timetable is already confirmed.** The rep sets Classboard, and it doesn't change on its own.

Now code compares every class update with the timetable (`differs_from_timetable`):

| The message | What Homing does |
|---|---|
| Says what the timetable says ("is tomorrow at 10am", "in HSLT B as usual") | Nothing: not news, and not kept. The trace says "says what the timetable says". |
| Has a change word ("moved", "won't hold", "no lecture", "cancelled", "online") | An alert, if the class is within 36 hours |
| Names a venue or a start time other than the timetable's ("will be in Hall C", "at 12pm") | An alert, if the class is within 36 hours |
| …and it's from a rep or the official group | "✅ It's from the rep, so it's confirmed." |
| …and it isn't | "⚠️ Not from the rep or official group yet. I'll tell you when they confirm it." |

> **Principle: the right time is part of the right information.** "Lab 4" at 8:05 the next morning is the same words and no use.

## One rumour is one alert, but only if you were actually told (Isreal's live test, 29 Nov)

In the second live test, Isreal posted "CSC 505 class tomorrow has moved to Hall C", twice. No alert came. The old rule said: "an earlier classmate already posted about this class, so this is a repeat". The earlier post was the "is tomorrow at 10am" message, kept before the timetable check existed. So a restatement silenced a real move.

Now a message is a repeat only if **everything it says was in an update the student was already alerted to**. Code reads what each message says: "moved", "off", "online", a venue other than the timetable's, a time other than the timetable's.

| Earlier (already sent to you) | Now | Alert? |
|---|---|---|
| nothing | "moved to Hall C" | yes |
| "moved to Hall C" | "moved to Hall C" again | no, nothing new |
| "moved to Hall C" | "No o, it's in Hall D" | yes, a different venue |
| "moved to Lab 4", kept for the brief because Monday was 62 hours off | "tomorrow is in Lab 4 o" | yes, you were never told |
| a classmate's "moved to Lab 4" | the rep: "Yes, it's in Lab 4" | yes, now confirmed |
| the rep's "it's in Lab 4" | the rep again, or a classmate echoing it | no |

A message that only restates the timetable is never counted or shown as "said before", in alerts or briefs.

## Deadlines say who backs them too (Isreal's live test, 29 Nov)

Isreal posted "TPD 501 test is next week Wednesday by 11am, it covers modules 1 to 3" as a classmate, not a rep. Homing sent "📌 New: TPD 501 Test, due Wed 2 Dec, 11am … On your calendar ✅" and built the kit. Isreal asked: it's not from the rep, so how do we know it's right?

We didn't. Code had checked that the words are really in the message, that the date was read right, and that TPD 501 is one of his courses. But one message from someone who isn't a rep, with no source given, has the lowest weight there is. The evidence rules still called it "settled", because nobody disagreed, and the alert didn't say otherwise. A class update would have said "not from a rep yet", so the two kinds of alert didn't match.

Now:

| Who said the date | The "New" or "moved" alert says |
|---|---|
| A rep | ✅ It's from the rep, so it's confirmed. |
| The official group | ✅ It's from the official group, so it's confirmed. |
| A classmate, with a document attached | 📎 It came with a document, but the rep or official group hasn't said it yet. I'll tell you as soon as they do. |
| A classmate, nothing more | ⚠️ The rep or official group hasn't said it yet, so it's likely, not confirmed. I'll tell you as soon as they do, or if anyone gives a different date. |

And that promise is kept. When a rep or the official group later gives **the same date**, the student gets one message:

```
✅ Confirmed: TPD 501 Test is due Wed 2 Dec, 11am

Ada Okafor (rep) posted the same date in Class Chat today at 5:10pm:
  │ Yes, TPD 501 test is Wednesday 11am

Nothing changes, you already had this date.
```

- **Only once.** The rep saying it again, or a classmate echoing the rep, sends nothing.
- **No new kit.** The date didn't change, so the case isn't run again and no tokens are spent.
- **A different date from the rep** was already handled: "🔄 has moved", with the rep's words.

An unconfirmed date is still planned for: being early costs nothing, being late costs marks.

**Limits:**
- An update with no course named is kept by the sorter but not placed on a class, because guessing the course could send the student to the wrong room.
- Two different venues from two classmates are both shown, not weighed like dates are; the rep's word is what marks one confirmed.
