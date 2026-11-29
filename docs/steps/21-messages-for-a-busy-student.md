# Step 21: Messages for a busy student

On 29 Nov Isreal tested Homing live and pushed back on the messages: they gave information, but not in the way a busy student thinks. His rule:

> Be intentional. Say who posted what, where and when, in one plain line. Only what's useful. Never ask the student to do something without saying why.

## What was wrong, and what it says now

**A new deadline.** The news was split over two lines, the source came last, and it ended with a claim that wasn't true.

Before:
```
📌 New: CSC 515 Assignment 2
Due Thu 3 Dec, 12pm

  │ CSC 515 assignment 2 is due Thursday by 12pm
— JSON, Homing

On your calendar ✅
```

Now:
```
📌 CSC 515 Assignment 2 is due Thu 3 Dec, 12pm

JSON posted this in Homing today at 4:57pm:
  │ CSC 515 assignment 2 is due Thursday by 12pm

⚠️ The rep or official group hasn't said it yet, so it's likely, not confirmed. I'll tell you as soon as they do, or if anyone gives a different date.
```

- **The headline is the news.** You know what this is about without reading further.
- **Who, where and when come in one line**, so you can judge it like you would if a friend forwarded it.
- **"On your calendar ✅" is gone.** Homing writes `calendar.ics` on the computer. It never reached the student's phone calendar, so the line wasn't true.

**A kit with nothing to go on.** This was the worst one.

Before:
```
🤔 CSC 515 Assignment 2: I couldn't put a kit together

CSC 515 Assignment 2 due date settled Thu 03 Dec 12:00 but scope, brief, format, venue and teaching files not found in messages or library after extensive searches

If you have the notes or the course outline, send them to me and I'll try again.
```

Now:
```
📝 CSC 515 Assignment 2 · Thu 3 Dec, 12pm

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
```

- **The model's own reason is gone.** It stays in the trace for us. The student gets what's missing, in their words.
- **"Send them to me and I'll try again" is gone.** It raised "for what? try what?", and nothing actually retried.
- **It says "I couldn't find", not "nobody has posted".** Homing only sees the groups it's in, so it says only what it knows.
- **For a test or quiz** it says "I couldn't find what the quiz covers", and the next step is "Ask someone in class what the quiz covers."

**A class change.** The headline now says what changed, as surely as the source allows:

```
🏫 CSC 505 tomorrow may be in Hall E, not HSLT B      ← a classmate said it
🏫 CSC 505 tomorrow is in Hall E, not HSLT B          ← the rep or official group said it
🏫 CSC 505 tomorrow may not hold                      ← "no lecture", "won't hold"
🏫 CSC 505 tomorrow may start at 12pm, not 10am
```

A new venue or time wins over "no": "No o, CSC 505 class tomorrow is in Hall E" is a move, not a cancellation.

**The others**, in the same shape:
- **Confirmed later:** "✅ Confirmed: … is due Thu 3 Dec, 12pm", then "Homing Official posted the same date…", then "Nothing changes, you already had this date."
- **Moved:** "🔄 CSC 515 Assignment 2 moved to Fri 4 Dec (it was Thu 3 Dec, 12pm)".
- **Settled after a dispute:** "✅ Settled: CSC 505 Test is due Fri 4 Dec, not Thu 3 Dec, 10am". The "not" is the part the student needs, because they'd been planning for Thursday. If only classmates settled it, the headline says "most now say Fri 4 Dec" and the warning stays.
- **Kit ready:** "📚 Your TPD 501 Test kit is ready · Wed 2 Dec, 11am", then "It covers", "To read: 7 pages from your notes, listed in the kit", what the lecturer stressed, past questions, and anything still missing. The step counts are gone.

## The alert limit was silently hiding news

In the same test, the "New" and "Confirmed" alerts for CSC 515 Assignment 2 were made but never sent. The cause was a limit of **5 alerts a day**, which nobody had agreed to. Testing had used all 5 up. The trace said "the rest wait for the next brief", but the student was told nothing.

Now:
- **The limit is 30 a day.** It's a guard against a runaway loop, not a quiet hour. Repeats are already dropped before an alert is made, so every alert is news.
- **If it's ever reached, Homing says so, once a day:** "📵 That's 30 alerts today, so I'm holding the rest so I don't flood you. Deadlines and class changes still show in your briefs."

> **Principle: a message the student can't act on is noise, and a silence they don't know about is worse.**

**Tested:** 205 tests pass. New tests cover each message's exact wording, `what_changed`, and the limit's one-time notice. The mock demo replays all 33 recorded answers. Every message in it was read through as a student would read it, and that's how the "Settled … not Thu 3 Dec" gap was found.
