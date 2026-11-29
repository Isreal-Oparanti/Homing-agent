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

What the student gets:

```
🏫 CPE 517: class update
Your next CPE 517 class: Mon 30 Nov, 8am (tomorrow) · Lab 2 (your timetable)

  │ Yes, CPE 517 tomorrow is in Lab 4, not Lab 2
— Ada Okafor (rep), Class Chat

✅ From a rep or the official group, so treat it as confirmed.

Said before about this class:
• "CPE 517 class tomorrow morning has moved to Lab 4" — Tolu Martins
```

> **Principle: the right time is part of the right information.** "Lab 4" at 8:05 the next morning is the same words and no use.

**Limits:**
- An update with no course named is kept by the sorter but not placed on a class, because guessing the course could send the student to the wrong room.
- Two different venues from two classmates are both shown, not weighed like dates are; the rep's word is what marks one confirmed.
