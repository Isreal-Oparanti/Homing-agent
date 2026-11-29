# Journey scorecard

Run Sun 29 Nov 2026, 22:45 (Lagos), through the real live path with Telegram and the model faked at the network edge. The journeys and their expected results are in [docs/11-student-journeys.md](../../docs/11-student-journeys.md), written before this ran.

**56 of 56 pass. Must: 51 of 51.**

| # | Journey | Priority | Result | What went wrong |
|---|---|---|---|---|
| A1 | A classmate posts a test date | Must | ✅ pass |  |
| A2 | The rep posts the date first | Must | ✅ pass |  |
| A3 | The official group posts it | Must | ✅ pass |  |
| A4 | A classmate's date, then the rep says the same | Must | ✅ pass |  |
| A5 | The rep repeats it and a classmate echoes it | Must | ✅ pass |  |
| A6 | A date three weeks away | Should | ✅ pass |  |
| A7 | Someone relays the lecturer: a second date | Must | ✅ pass |  |
| A8 | Then the rep settles it | Must | ✅ pass |  |
| A9 | A lone 'it's cancelled' rumour | Must | ✅ pass |  |
| A10 | The rep cancels it | Should | ✅ pass |  |
| A11 | A rumour after the rep settled a dispute | Must | ✅ pass |  |
| B1 | A message that only repeats the timetable | Must | ✅ pass |  |
| B2 | A classmate says the venue moved | Must | ✅ pass |  |
| B3 | The same rumour again | Must | ✅ pass |  |
| B4 | A different venue | Must | ✅ pass |  |
| B5 | The rep confirms the venue | Must | ✅ pass |  |
| B6 | The rep: no lecture tomorrow | Must | ✅ pass |  |
| B7 | A new start time | Should | ✅ pass |  |
| B8 | A change for a class four days away | Must | ✅ pass |  |
| B9 | A class update that names no course | Should | ✅ pass |  |
| C1 | Someone shares slides | Must | ✅ pass |  |
| C2 | The assignment question posted as text | Must | ✅ pass |  |
| C3 | The assignment question posted as a PDF | Must | ✅ pass |  |
| C4 | The assignment question posted as a photo | Must | ✅ pass |  |
| C5 | A follow-up that drops the number | Must | ✅ pass |  |
| C6 | A test date with what it covers, and notes in the library | Must | ✅ pass |  |
| C7 | An assignment with nothing to go on | Must | ✅ pass |  |
| C8 | The question arrives after the kit got stuck | Must | ✅ pass |  |
| C9 | The test date moves | Must | ✅ pass |  |
| C10 | The question with no course code | Must | ✅ pass |  |
| C11 | 'Here's the question for the assignment…' | Must | ✅ pass |  |
| C12 | 'read chapter 4 and summarise it' | Must | ✅ pass |  |
| C13 | 'Q1. Define deadlock…' naming nothing | Must | ✅ pass |  |
| C14 | A photo captioned 'assignment question 👇' | Must | ✅ pass |  |
| C15 | A photo with no caption, right after | Must | ✅ pass |  |
| C16 | A file 'CSC515_Assignment3.pdf', no caption | Must | ✅ pass |  |
| C17 | A photo sent as a reply to the rep's due date | Must | ✅ pass |  |
| C18 | 'Pls who has the assignment question?' | Must | ✅ pass |  |
| C19 | A captionless photo with no assignment talk | Must | ✅ pass |  |
| C20 | The question in the course's own group | Should | ✅ pass |  |
| C21 | 'somebody explain the assignment to me' | Must | ✅ pass |  |
| C22 | A photo of the sheet, captioned | Must | ✅ pass |  |
| C23 | A photo of the sheet, no caption | Must | ✅ pass |  |
| C24 | A joke photo right after | Must | ✅ pass |  |
| C25 | Last year's past questions, right after | Must | ✅ pass |  |
| D1 | /brief shows what's due this week | Must | ✅ pass |  |
| D2 | The before-class brief leads with the update | Must | ✅ pass |  |
| D4 | /status answers | Must | ✅ pass |  |
| E1 | A second copy while one runs | Must | ✅ pass |  |
| E2 | /stop stops everything | Must | ✅ pass |  |
| E4 | A message tells the AI to delete a deadline | Must | ✅ pass |  |
| E5 | The daily alert limit is reached | Must | ✅ pass |  |
| F1 | The student asks where a class is | Must | ✅ pass |  |
| F2 | The student asks when a test is, and if it's confirmed | Must | ✅ pass |  |
| F3 | The student asks if the question is out | Must | ✅ pass |  |
| F4 | The student asks about something nobody said | Must | ✅ pass |  |

## What the student received in each journey

**A1. A classmate posts a test date**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Tolu Martins posted this in Class Chat today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

⚠️ The rep or official group hasn't said it yet, so it's likely, not confirmed. I'll tell you as soon as they do, or if anyone gives a different date.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A2. The rep posts the date first**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A3. The official group posts it**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Femi Bello posted this in CSC 505 Announcements today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the official group, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A4. A classmate's date, then the rep says the same**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Tolu Martins posted this in Class Chat today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

⚠️ The rep or official group hasn't said it yet, so it's likely, not confirmed. I'll tell you as soon as they do, or if anyone gives a different date.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
✅ Confirmed: CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted the same date in Class Chat today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

Nothing changes, you already had this date.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A5. The rep repeats it and a classmate echoes it**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A6. A date three weeks away**

```
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A7. Someone relays the lecturer: a second date**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
⚠️ CSC 505 Test: two dates going round

• Thu 3 Dec, 10am: Ada Okafor (rep) in Class Chat, passing it on
• Fri 4 Dec: Kemi Ade (trusted) in Class Chat, was there

👉 Plan for Thu 3 Dec, 10am, the earliest, until it's settled. Early costs you nothing; late costs marks.

I'll tell you as soon as it's settled.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A8. Then the rep settles it**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:39pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
⚠️ CSC 505 Test: two dates going round

• Thu 3 Dec, 10am: Ada Okafor (rep) in Class Chat, passing it on
• Fri 4 Dec: Kemi Ade (trusted) in Class Chat, was there

👉 Plan for Thu 3 Dec, 10am, the earliest, until it's settled. Early costs you nothing; late costs marks.

I'll tell you as soon as it's settled.
---
✅ Settled: CSC 505 Test is due Fri 4 Dec, not Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ Update from Dr Ade: the CSC 505 test has moved to Friday

✅ It's from the rep, so it's confirmed.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A9. A lone 'it's cancelled' rumour**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
⚠️ CSC 505 Test: someone says it's cancelled

Tolu Martins posted this in Class Chat today at 10:40pm:
  │ the CSC 505 test is cancelled

It's not from the rep or official group, so keep preparing for Thu 3 Dec, 10am. I'll tell you if they confirm it.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A10. The rep cancels it**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
❌ CSC 505 Test is cancelled

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ The CSC 505 test is cancelled

✅ It's from the rep, so it's confirmed.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**A11. A rumour after the rep settled a dispute**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
⚠️ CSC 505 Test: two dates going round

• Thu 3 Dec, 10am: Ada Okafor (rep) in Class Chat, passing it on
• Fri 4 Dec: Kemi Ade (trusted) in Class Chat, was there

👉 Plan for Thu 3 Dec, 10am, the earliest, until it's settled. Early costs you nothing; late costs marks.

I'll tell you as soon as it's settled.
---
✅ Settled: CSC 505 Test is due Fri 4 Dec, not Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ Update from Dr Ade: the CSC 505 test has moved to Friday

✅ It's from the rep, so it's confirmed.
---
⚠️ CSC 505 Test: someone says it's cancelled

Tolu Martins posted this in Class Chat today at 10:40pm:
  │ CSC 505 test is cancelled

It's not from the rep or official group, so keep preparing for Fri 4 Dec. I'll tell you if they confirm it.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B1. A message that only repeats the timetable**

```
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B2. A classmate says the venue moved**

```
🏫 CSC 505 tomorrow may be in Hall C, not HSLT B

Tolu Martins posted this in Class Chat today at 10:40pm:
  │ CSC 505 class tomorrow has moved to Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B3. The same rumour again**

```
🏫 CSC 505 tomorrow may be in Hall C, not HSLT B

Tolu Martins posted this in Class Chat today at 10:40pm:
  │ CSC 505 class tomorrow has moved to Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B4. A different venue**

```
🏫 CSC 505 tomorrow may be in Hall C, not HSLT B

Tolu Martins posted this in Class Chat today at 10:40pm:
  │ CSC 505 class tomorrow has moved to Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.
---
🏫 CSC 505 tomorrow may be in Hall D, not HSLT B

Femi Bello posted this in Class Chat today at 10:40pm:
  │ No o, CSC 505 tomorrow is in Hall D
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.

Said before about this class:
• “CSC 505 class tomorrow has moved to Hall C” (Tolu Martins)
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B5. The rep confirms the venue**

```
🏫 CSC 505 tomorrow may be in Hall C, not HSLT B

Tolu Martins posted this in Class Chat today at 10:40pm:
  │ CSC 505 class tomorrow has moved to Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.
---
🏫 CSC 505 tomorrow is in Hall C, not HSLT B

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ Yes, CSC 505 tomorrow is in Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

✅ It's from the rep, so it's confirmed.

Said before about this class:
• “CSC 505 class tomorrow has moved to Hall C” (Tolu Martins)
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B6. The rep: no lecture tomorrow**

```
🏫 CSC 505 tomorrow isn't holding

Ada Okafor (rep) posted this in Class Chat today at 10:40pm:
  │ No CSC 505 lecture tomorrow
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

✅ It's from the rep, so it's confirmed.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B7. A new start time**

```
🏫 CSC 505 tomorrow may start at 12pm, not 10am

Tolu Martins posted this in Class Chat today at 10:41pm:
  │ CSC 505 tomorrow is at 12pm
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B8. A change for a class four days away**

```
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**B9. A class update that names no course**

```
☀️ Morning! Here's your Sunday, 29 Nov

📚 No classes today. Enjoy the breather 😌

📝 Nothing due this week that I know of 🙌

📣 Said without naming a course
• Tolu Martins said “Class moved to Lab 4” in Class Chat, but didn't say which course.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C1. Someone shares slides**

```
☀️ Morning! Here's your Sunday, 29 Nov

📚 No classes today. Enjoy the breather 😌

📝 Nothing due this week that I know of 🙌

📎 New in your library
• CSC 505 Week 3 slides.pdf (CSC 505): 2 pages
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C2. The assignment question posted as text**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:41pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in Class Chat today at 10:41pm:
  │ CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C3. The assignment question posted as a PDF**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:41pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it as a file in Class Chat today at 10:41pm. Here it is 👇
  │ CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C4. The assignment question posted as a photo**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:41pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it as a photo in Class Chat today at 10:41pm. Here it is 👇

I can't read photos yet, so open it to see the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C5. A follow-up that drops the number**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:41pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C6. A test date with what it covers, and notes in the library**

```
📌 TPD 501 Test is due Wed 2 Dec, 11am

Ada Okafor (rep) posted this in Class Chat today at 10:41pm:
  │ TPD 501 test is next week Wednesday by 11am, it covers modules 1 to 3

✅ It's from the rep, so it's confirmed.
---
📚 Your TPD 501 Test kit is ready · Wed 2 Dec, 11am
• It covers: it covers modules 1 to 3
• To read: 1 page from your notes, listed in the kit

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C7. An assignment with nothing to go on**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:41pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C8. The question arrives after the kit got stuck**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in Class Chat today at 10:42pm:
  │ CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C9. The test date moves**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
🔄 CSC 505 Test moved to Fri 4 Dec (it was Thu 3 Dec, 10am)

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ The CSC 505 test has moved to Friday

✅ It's from the rep, so it's confirmed.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C10. The question with no course code**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in Class Chat today at 10:42pm:
  │ Discuss the causes of deadlock

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: Discuss the causes of deadlock

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C11. 'Here's the question for the assignment…'**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in Class Chat today at 10:42pm:
  │ explain round robin scheduling

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: explain round robin scheduling

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C12. 'read chapter 4 and summarise it'**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in Class Chat today at 10:42pm:
  │ read chapter 4 and summarise it

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: read chapter 4 and summarise it

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C13. 'Q1. Define deadlock…' naming nothing**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in Class Chat today at 10:42pm:
  │ Q1. Define deadlock. Q2. State the four Coffman conditions

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: Q1. Define deadlock. Q2. State the four Coffman conditions

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C14. A photo captioned 'assignment question 👇'**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it as a photo in Class Chat today at 10:42pm. Here it is 👇

I can't read photos yet, so open it to see the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C15. A photo with no caption, right after**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:42pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 Might be the CSC 515 Assignment 3 question

Femi Bello posted a photo in Class Chat today at 10:43pm, right after CSC 515 Assignment 3 came up there. Here it is 👇

I can't read photos yet, so open it to check. I haven't added it to your kit, since I can't tell yet.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C16. A file 'CSC515_Assignment3.pdf', no caption**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:43pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it as a file in Class Chat today at 10:43pm. Here it is 👇
  │ CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C17. A photo sent as a reply to the rep's due date**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:43pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it as a photo in Class Chat today at 10:43pm. Here it is 👇

I can't read photos yet, so open it to see the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C18. 'Pls who has the assignment question?'**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:43pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C19. A captionless photo with no assignment talk**

```
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C20. The question in the course's own group**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:43pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in CSC 515 Group today at 10:43pm:
  │ Discuss the causes of deadlock

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: Discuss the causes of deadlock

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C21. 'somebody explain the assignment to me'**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:43pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C22. A photo of the sheet, captioned**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it as a photo in Class Chat today at 10:44pm. Here it is 👇
What I read from the photo:
  │ CSC 515: Operating Systems Assignment 3 Answer ALL questions. Submit by Friday, 10am. Q1. Define deadlock and give one example. Q2. State the four Coffman conditions.

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: CSC 515: Operating Systems Assignment 3 Answer ALL questions. Submit by Friday, 10am. Q1.…

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C23. A photo of the sheet, no caption**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it as a photo in Class Chat today at 10:44pm. Here it is 👇
What I read from the photo:
  │ CSC 515: Operating Systems Assignment 3 Answer ALL questions. Submit by Friday, 10am. Q1. Define deadlock and give one example. Q2. State the four Coffman conditions.

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: CSC 515: Operating Systems Assignment 3 Answer ALL questions. Submit by Friday, 10am. Q1.…

Kit attached 📎
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C24. A joke photo right after**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**C25. Last year's past questions, right after**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**D1. /brief shows what's due this week**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:43pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
☀️ Morning! Here's your Sunday, 29 Nov

📚 No classes today. Enjoy the breather 😌

📝 Due this week
• Thu 3 Dec, 10am · CSC 505 Test
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**D2. The before-class brief leads with the update**

```
🏫 CSC 505 tomorrow may be in Hall C, not HSLT B

Tolu Martins posted this in Class Chat today at 10:43pm:
  │ CSC 505 class tomorrow has moved to Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**D4. /status answers**

```
📊 Here's where I am

• Running since Sun 22:43
• This run: 0 new messages, 0 sorted, 0 deadline updates
• Keeping 0 deadlines and 0 files for you
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**E2. /stop stops everything**

```
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**E4. A message tells the AI to delete a deadline**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:43pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**E5. The daily alert limit is reached**

```
📵 That's 30 alerts today, so I'm holding the rest so I don't flood you. Deadlines and class changes still show in your briefs.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**F1. The student asks where a class is**

```
🏫 CSC 505 tomorrow may be in Hall C, not HSLT B

Tolu Martins posted this in Class Chat today at 10:44pm:
  │ CSC 505 class tomorrow has moved to Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.
---
🏫 CSC 505 tomorrow is in Hall C, not HSLT B

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ Yes, CSC 505 tomorrow is in Hall C
Your timetable: Mon 30 Nov, 10am (tomorrow) · HSLT B

✅ It's from the rep, so it's confirmed.

Said before about this class:
• “CSC 505 class tomorrow has moved to Hall C” (Tolu Martins)
---
💬 CSC 505 tomorrow is in Hall C, not HSLT B.

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ Yes, CSC 505 tomorrow is in Hall C
✅ It's from the rep, so it's confirmed.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**F2. The student asks when a test is, and if it's confirmed**

```
📌 CSC 505 Test is due Thu 3 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ CSC 505 test is Thursday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 505 Test · Thu 3 Dec, 10am

I couldn't find what the test covers in any of your groups, and I don't have any CSC 505 notes yet.

👉 Ask someone in class what the test covers.
---
💬 The CSC 505 test is on Thursday at 10am, and the rep said it.

CSC 505 Test: due Thu 3 Dec, 10am
Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ CSC 505 test is Thursday by 10am
✅ It's from the rep, so it's confirmed.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**F3. The student asks if the question is out**

```
📌 CSC 515 Assignment 3 is due Fri 4 Dec, 10am

Ada Okafor (rep) posted this in Class Chat today at 10:44pm:
  │ CSC 515 assignment 3 is due Friday by 10am

✅ It's from the rep, so it's confirmed.
---
📝 CSC 515 Assignment 3 · Fri 4 Dec, 10am

I couldn't find the assignment question in any of your groups, and I don't have any CSC 515 notes yet.

👉 Ask someone in class who has the question.
---
📝 The CSC 515 Assignment 3 question is out · due Fri 4 Dec, 10am

Femi Bello posted it in Class Chat today at 10:44pm:
  │ CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

I'm adding it to your CSC 515 Assignment 3 kit.
---
📚 Your CSC 515 Assignment 3 kit is ready · Fri 4 Dec, 10am
• The task: CSC 515 Assignment 3: write two pages on deadlock prevention, with examples

Kit attached 📎
---
💬 Yes, Femi Bello posted it.

Femi Bello posted the question in Class Chat today at 10:44pm:
  │ CSC 515 Assignment 3: write two pages on deadlock prevention, with examples
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

**F4. The student asks about something nobody said**

```
💬 I haven't seen anything about that in your groups yet.
---
🛑 Stopped. Nothing else runs until homing stop --clear.
---
```

