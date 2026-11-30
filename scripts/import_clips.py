"""Copy every clip in data/clips.csv into data/<clip_id>/clip.mp4 (git-ignored). Local only, calls nothing.

    python scripts/import_clips.py

  source week4       ->  ../week4/data/<clip_id>/clip.mp4
  source flow_week5  ->  ~/Documents/Fortune AI Docs/Week 5/Clips/<clip_id>.mp4  (where you save the Flow clips)
Clips already imported are skipped; missing ones are listed.
"""

import csv
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = {
    "week4": lambda c: ROOT.parent / "week4" / "data" / c / "clip.mp4",
    "flow_week5": lambda c: Path.home() / "Documents" / "Fortune AI Docs" / "Week 5" / "Clips" / f"{c}.mp4",
}

copied, have, missing = [], [], []
for row in csv.DictReader(open(ROOT / "data" / "clips.csv")):
    cid = row["clip_id"]
    dest = ROOT / "data" / cid / "clip.mp4"
    if dest.exists():
        have.append(cid)
        continue
    src = SOURCES[row["source"]](cid)
    if not src.exists():
        missing.append(f"{cid}  (expected at {src})")
        continue
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    copied.append(cid)
print(f"copied {len(copied)}, already there {len(have)}, missing {len(missing)}")
for m in missing:
    print(f"  missing: {m}")
