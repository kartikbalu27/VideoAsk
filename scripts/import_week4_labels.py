"""Turn the checked Week 4 event labels into Week 5 labels for the `fall` question. Local only.

    python scripts/import_week4_labels.py

For each Week 4 clip in data/clips.csv:
  fall   ->  unclear from `onset` to `ground` (falling, not yet down), then yes from `ground` to the clip's end
  other  ->  no rows: "no" throughout (sits, kneels, lie-downs, crouch and walk are look-alike or plain "no")
All rows are marked checked = user, since the user checked every Week 4 label. Won't overwrite existing labels.
"""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W4 = ROOT.parent / "week4" / "data"
COLUMNS = ["question_id", "kind", "start_s", "end_s", "checked", "notes"]

for row in csv.DictReader(open(ROOT / "data" / "clips.csv")):
    if row["source"] != "week4":
        continue
    cid = row["clip_id"]
    dest = ROOT / "data" / cid / "labels.csv"
    if dest.exists():
        print(f"{cid:22s} labels.csv exists, left alone")
        continue
    src = W4 / cid / "labels_events.csv"
    events = list(csv.DictReader(open(src))) if src.exists() else []
    out = []
    for e in events:
        if e["label"] == "fall":
            out.append({"question_id": "fall", "kind": "unclear", "start_s": e["onset_s"], "end_s": e["ground_s"],
                        "checked": "user", "notes": "falling, not yet down (Week 4 onset to ground)"})
            out.append({"question_id": "fall", "kind": "yes", "start_s": e["ground_s"], "end_s": e["end_s"],
                        "checked": "user", "notes": f"Week 4 label: {e['notes']}"})
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(out)
    print(f"{cid:22s} {len(out)} rows" + ("" if out else " (no throughout)"))
