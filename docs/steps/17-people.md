# Step 17: Who to believe: all the reps, and the classmates you trust

Layer 3 of [plan v2](../PLAN.md#6-who-to-believe). Isreal's class has several reps, and some classmates whose word people trust, "even though it doesn't automatically mean they are right all the time". Homing knew one rep, and treated everyone else the same.

**What works now:**
- **Several reps.** Setup proposes the top rep, plus anyone else who posts regularly in the announcements group (at least 3 posts and 5% of them). It asks once to confirm the list (`agent/setup.py`). Every rep counts as the official voice, everywhere.
- **Trusted classmates, chosen by the student.** Setup asks once, as an optional question: "anyone whose word on dates you usually trust?". The answer is saved with `homing setup --set trusted=NAME,NAME`. A trusted classmate's claim gets **+1 weight**, as one input among the others. It never gets a rep's standing, and it never makes a date "backed".
- **Names as people type them** (`verify/people.py`). "kemi" finds a contact saved as "Kemi O. 🔥". "ade" finds "Ade Bello" but not "Adeola". A phone number matches on its last 10 digits, so "+234 812 345 6789" and "08123456789" are the same person.
- **Every message says who's who.** Alerts, the case file, `homing deadlines --evidence` and the planner's view of the claims all say "Ada (rep)" or "Kemi (trusted)".
- **`homing setup --people`** re-checks the reps any time. It only suggests and never overwrites. It also lists who posts the most deadlines, changes and class updates, where the student can spot a rep who never posts in the announcements group, or someone they trust.
- Changing reps or trusted classmates with `--set` re-weighs every deadline at once.

**Tested for real (Sat 28 Nov)**, on Isreal's store, printing counts only and no names:

| Check | Result |
|---|---|
| The announcements group, last year | 65 real posts (7 more were deleted). One person wrote 49; nobody else wrote more than 2. |
| Reps found | One, sure. The second rep doesn't post in the announcements group, so no rule over that group can find them. |
| The four names Isreal gave (two reps, two trusted) | **None matches a sender name in the exports.** The phone has saved them differently, or as numbers. So the student must set them the way WhatsApp shows them, and `--people` lists the likely people to choose from. |
| `--people` on real data | 1 likely rep, then the 6 people who post the most deadlines and changes (10, 10, 9, 7, 5 and 5 such messages). The detected rep posts 7, so two classmates post more deadline news than the rep does. |

169 tests pass, 6 of them new (`tests/test_people.py`).

---

## Part 1: Why trust is +1 and nothing more

The rules weigh how someone knows, not who they are ([05](../05-verification.md#evidence-rules)). Trust is the one exception, so it's kept small:

| Who says "Friday" | Weight |
|---|---|
| A classmate, passing it on | 1 |
| A trusted classmate, passing it on | 2 |
| A classmate who was in class | 2 |
| A trusted classmate who was in class | 3 |
| A rep | 3, and backed |

So a trusted classmate passing on an old message still loses to a rep who was in class. And because trust never makes a date "backed", a trusted classmate alone can't settle a date that means less work (a later date, or "cancelled"). The playing-safe rule still applies to them.

> **Principle: let the student's knowledge in, but only as evidence.** Isreal knows things about the class that no rule can learn. That knowledge goes in as one input the rules can weigh, never as an override.

## Part 2: What the real data said

The plan expected setup to find every rep from the announcements group. The real group says otherwise: one person writes almost everything there, and the second rep never posts. And none of the names Isreal gave appears in the exports, because a WhatsApp export uses whatever the phone saved.

So the honest design is:
- **detect what can be detected:** the rep who runs the announcements group;
- **show the student who's likely:** the busiest posters of deadline news;
- **let the student say the rest,** once, the way their phone shows the names.

Learning who's usually right from history is still left for after the hackathon. The 45 sorted days had no disagreements to learn from ([PLAN §6](../PLAN.md#6-who-to-believe)).

> **Principle: when the data can't answer, ask once, and make the asking easy.**

**Still to do:**
- Isreal: run `homing setup --people`, then `homing setup --set reps=…` and `--set trusted=…` with the names as WhatsApp shows them. Those names stay in the local profile, never in the repo.
- Layer 4: revision sessions in free time.
