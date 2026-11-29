"""Step 1 check: do video-ask's Jev answers match Week 4's for the same frames and question?

    python scripts/compare_with_week4.py out/d4_week4_wording ../week4/data/d4_fall_forward/jev.csv

Prints each look's P(yes) side by side and the largest difference. Calls nothing.
"""

import csv
import sys

new = {float(r["time_s"]): r["p_yes"] for r in csv.DictReader(open(f"{sys.argv[1]}/timeline.csv"))}
old = {float(r["time_s"]): r["p_yes"] for r in csv.DictReader(open(sys.argv[2]))}
diffs = []
print(" time   week4   week5")
for t in sorted(set(new) | set(old)):
    a, b = old.get(t, ""), new.get(t, "")
    print(f"{t:5.1f}  {a:>6}  {b:>6}")
    if a and b:
        diffs.append(abs(float(a) - float(b)))
print(f"{len(diffs)} looks compared; largest difference {max(diffs):.3f}" if diffs else "nothing to compare")
