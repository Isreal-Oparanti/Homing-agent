"""Write the made-up demo class: two weeks of chats in two groups, the files shared in them, a profile.

Everything here is invented: the people, the messages and the documents. The course codes
look like real ones so the story reads naturally. Run from the repo root:

    uv run python scripts/make_demo_class.py

It writes demo/class/week1/, demo/class/week2/ and demo/class/profile.json. The PDFs are
made with homing.reading.pdf_writer, so pypdf reads them the way it reads a lecturer's.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from homing.reading.pdf_writer import write_pdf

ROOT = Path(__file__).resolve().parent.parent / "demo" / "class"
ANNOUNCEMENTS = "CSC 505 Announcements"
CHAT = "Class Chat"

OUTLINE = [
    "CSC 505 Operating Systems\nLecturer: Dr Ade\n\nCourse outline\n"
    "Chapter 1: Introduction to operating systems\nChapter 2: Processes and threads\n"
    "Chapter 3: Process scheduling\nChapter 4: Deadlocks\nChapter 5: Memory management",
    "Assessment\nTest 1: Thursday 3 December 2026, 10am, Hall B. It covers chapters 1 to 4.\n"
    "Format: CBT, 40 questions in 45 minutes.\nExam: January 2027, all chapters.\n"
    "Attendance below 75% means you can't sit the exam.",
]
SLIDES = [
    "CSC 505 Week 3: Process scheduling\nThe scheduler decides which ready process runs next on the CPU.",
    "Scheduling criteria\nCPU utilisation, throughput, turnaround time, waiting time and response time.",
    "First come, first served (FCFS)\nProcesses run in the order they arrive. Short jobs can wait behind long ones.",
    "Shortest job first (SJF)\nThe process with the shortest next CPU burst runs first. It gives the lowest average waiting time.",
    "Round robin (RR)\nEach process gets a time quantum in turn. When the quantum ends, it goes to the back of the queue.",
    "Worked example\nThis will definitely come out in the test: computing the average waiting time for FCFS, SJF and RR.",
]
PAST_QUESTIONS = [
    "CSC 505 Test, 2024\nQ1. Define an operating system and list three of its functions.\n"
    "Q2. Draw the five-state process model and explain each transition.",
    "Q3. Using round robin with a time quantum of 4 ms, compute the average waiting time for P1, P2 and P3.\n"
    "Q4. Explain paging and the role of the page table.",
    "Q5. State the four conditions necessary for deadlock.\n"
    "Q6. Explain the banker's algorithm for deadlock avoidance.",
]

# (date, time, sender, text, file) for each group and week. A file named here but not
# written below stands for one the export left out.
WEEK1 = {
    ANNOUNCEMENTS: [
        ("16/11/2026", "08:05", "Ada Okafor", "Good morning class. Here is the CSC 505 course outline from Dr Ade. Please read it.",
         "CSC505 course outline.pdf"),
        ("23/11/2026", "18:20", "Ada Okafor",
         "CSC 505: the first test is next week Thursday by 10am, chapters 1 to 4. "
         "Dr Ade said process scheduling will definitely come out.", None),
    ],
    CHAT: [
        ("16/11/2026", "09:12", "Bayo Hassan", "Good morning guys", None),
        ("16/11/2026", "09:15", "Tolu Martins", "Morning! Who's going for the CPE 517 lab today?", None),
        ("16/11/2026", "11:40", "Femi Adeyemi", "Abeg who has a charger in Hall B", None),
        ("17/11/2026", "14:02", "Kemi Bello", "Here are the CSC 505 week 3 slides on scheduling", "CSC505 Week 3 slides.pdf"),
        ("17/11/2026", "14:05", "Bayo Hassan", "Thank you Kemi 🙏", None),
        ("18/11/2026", "10:30", "Tolu Martins", "lol the CPE 517 lecturer didn't come again", None),
        ("18/11/2026", "19:44", "Uche Obi", "Course registration closes Friday 27 November, don't forget", None),
        ("19/11/2026", "08:01", "Femi Adeyemi", "Anyone going to the café after class?", None),
        ("20/11/2026", "16:20", "Bayo Hassan", "Please who has CSC 505 past questions?", None),
        ("20/11/2026", "16:31", "Femi Adeyemi", "CSC 505 2024 test questions", "CSC505 PQ 2024.pdf"),
        ("21/11/2026", "12:10", "Uche Obi", "Who wants to play football on Saturday?", None),
        ("22/11/2026", "20:15", "Tolu Martins", "This weekend went too fast 😩", None),
        ("24/11/2026", "13:05", "Tolu Martins",
         "I was in class today, Dr Ade said the CSC 505 test is next week Friday", None),
        ("24/11/2026", "13:09", "Bayo Hassan", "Wait, Thursday or Friday?", None),
        ("25/11/2026", "09:30", "Uche Obi", "Has anyone started the CPE 517 reading?", None),
        ("26/11/2026", "17:48", "Kemi Bello", "Chapter 4 notes for CSC 505, deadlocks", "Ch4 notes.pdf"),
        ("27/11/2026", "08:12", "Femi Adeyemi", "Happy Friday people 🎉", None),
    ],
}
WEEK2 = {  # Sunday evening, before Monday's CPE 517 class
    ANNOUNCEMENTS: [
        ("29/11/2026", "19:30", "Ada Okafor",
         "Update from Dr Ade: the CSC 505 test has moved to Friday 4 December, same time, Hall B.", None),
    ],
    CHAT: [
        ("29/11/2026", "19:41", "Bayo Hassan", "Phew, one more day to read", None),
        ("29/11/2026", "20:05", "Tolu Martins", "CPE 517 class tomorrow morning has moved to Lab 4", None),
        ("29/11/2026", "20:20", "Ada Okafor", "Yes, CPE 517 tomorrow is in Lab 4, not Lab 2", None),
    ],
}
FILES = {"CSC505 course outline.pdf": OUTLINE, "CSC505 Week 3 slides.pdf": SLIDES, "CSC505 PQ 2024.pdf": PAST_QUESTIONS}

PROFILE = {
    "courses": ["CSC 505", "CPE 517"],
    "official_channels": [ANNOUNCEMENTS],
    "reps": ["Ada Okafor"],
    "trusted": ["Kemi"],
    "timetable": [
        {"day": "Monday", "start": "08:00", "end": "10:00", "course": "CPE 517", "venue": "Lab 2"},
        {"day": "Thursday", "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "Hall B"},
    ],
    "setup_finished": True,
}


def write_week(folder: Path, groups: dict) -> None:
    for group, lines in groups.items():
        target = folder / group
        target.mkdir(parents=True, exist_ok=True)
        rows = []
        for day, time, sender, text, file in lines:
            body = f"{file} (file attached)\n{text}" if file else text
            rows.append(f"{day}, {time} - {sender}: {body}")
            if file in FILES:
                write_pdf(target / file, FILES[file])
        (target / f"{group}.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> None:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    write_week(ROOT / "week1", WEEK1)
    write_week(ROOT / "week2", WEEK2)
    (ROOT / "profile.json").write_text(json.dumps(PROFILE, indent=2), encoding="utf-8")
    print(f"Demo class written to {ROOT}")


if __name__ == "__main__":
    main()
