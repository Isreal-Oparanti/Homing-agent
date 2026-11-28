"""Score a graded E1 sheet: how often each model got the kind right, and how many deadlines it missed.

    uv run python scripts/score_sort_eval.py .homing/evals/sort-eval-<run>.csv

The pass mark (set 28 Nov, before looking): no more than 1 in 10 real deadlines or
changes missed.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

KINDS = ["material", "deadline", "change", "class_update", "detail", "noise"]
MATTERS = {"deadline", "change"}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sheet = Path(sys.argv[1])
    with sheet.open(encoding="utf-8-sig", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r.get("RIGHT_KIND", "").strip()]
    bad = [r["row"] for r in rows if r["RIGHT_KIND"].strip().lower() not in KINDS]
    if bad:
        print(f"These rows have a RIGHT_KIND that isn't one of {KINDS}: {', '.join(bad)}")
        return 1
    print(f"{len(rows)} graded rows\n")
    truth = Counter(r["RIGHT_KIND"].strip().lower() for r in rows)
    print("What the messages really were: " + ", ".join(f"{k} {truth[k]}" for k in KINDS))

    for model in ("ember", "spark"):
        right = sum(r[f"{model}_kind"] == r["RIGHT_KIND"].strip().lower() for r in rows)
        real = [r for r in rows if r["RIGHT_KIND"].strip().lower() in MATTERS]
        missed = [r for r in real if r[f"{model}_kind"] not in MATTERS]
        false = [r for r in rows if r[f"{model}_kind"] in MATTERS and r["RIGHT_KIND"].strip().lower() not in MATTERS]
        per_kind = []
        for kind in KINDS:
            total = sum(1 for r in rows if r["RIGHT_KIND"].strip().lower() == kind)
            hit = sum(1 for r in rows if r["RIGHT_KIND"].strip().lower() == kind and r[f"{model}_kind"] == kind)
            if total:
                per_kind.append(f"{kind} {hit}/{total}")
        missed_rate = len(missed) / len(real) if real else 0.0
        verdict = "PASS" if missed_rate <= 0.10 else "FAIL"
        print(f"\n{model}: {right}/{len(rows)} right ({right / len(rows):.0%})")
        print(f"  by kind: {', '.join(per_kind)}")
        print(f"  real deadlines or changes missed: {len(missed)} of {len(real)} ({missed_rate:.0%}) -> {verdict} (pass mark: 10% or fewer)")
        print(f"  false deadlines or changes: {len(false)}")
        if missed:
            print(f"  missed rows: {', '.join(r['row'] for r in missed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
