"""Contact sheets for labelling: one frame every 0.25 s, stamped with its time. Local only.

    python scripts/contact_sheet.py [clip_id ...]      # default: every imported clip without a sheet

Writes data/<clip_id>/contact_sheet.jpg (git-ignored).
"""

import csv
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from video_ask.looks import extract_frames  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STEP, COLS, THUMB_W = 0.25, 8, 240


def sheet(clip_id: str) -> Path:
    video = ROOT / "data" / clip_id / "clip.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        frames = extract_frames(video, Path(tmp), STEP)
        font = ImageFont.load_default(size=15)
        thumbs = []
        for t, p in frames:
            with Image.open(p) as im:
                th = im.convert("RGB").resize((THUMB_W, round(im.height * THUMB_W / im.width)))
            d = ImageDraw.Draw(th)
            d.rectangle((0, 0, 58, 19), fill="black")
            d.text((3, 1), f"{t:5.2f}", fill="white", font=font)
            thumbs.append(th)
    th_h = thumbs[0].height
    rows = -(-len(thumbs) // COLS)
    out = Image.new("RGB", (COLS * THUMB_W, rows * th_h))
    for i, im in enumerate(thumbs):
        r, c = divmod(i, COLS)
        out.paste(im, (c * THUMB_W, r * th_h))
    dest = video.parent / "contact_sheet.jpg"
    out.save(dest, quality=85)
    print(f"{clip_id:22s} {len(thumbs)} thumbs -> {dest.relative_to(ROOT)}")
    return dest


if __name__ == "__main__":
    ids = sys.argv[1:] or [r["clip_id"] for r in csv.DictReader(open(ROOT / "data" / "clips.csv"))
                           if (ROOT / "data" / r["clip_id"] / "clip.mp4").exists()
                           and not (ROOT / "data" / r["clip_id"] / "contact_sheet.jpg").exists()]
    for c in ids:
        sheet(c)
