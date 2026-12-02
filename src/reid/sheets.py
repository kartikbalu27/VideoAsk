"""Contact sheets for labelling: a frame every 0.25 s with each ByteTrack box and its ID drawn on."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .data import DATA, pieces, read_tracks
from .pictures import read_frames

COLOURS = [(230, 30, 30), (30, 160, 230), (40, 190, 70), (240, 170, 0), (200, 60, 220), (0, 200, 200),
           (255, 120, 160), (150, 110, 60)]
EVERY_S, TW, TH, COLS = 0.25, 427, 240, 4


def sheet(cid: str, dest: Path | None = None) -> Path:
    d = DATA / cid
    frames = read_tracks(d / "tracks_bytetrack.jsonl")
    fps = len(frames) / (frames[-1].t + 1e-9) if len(frames) > 1 else 24
    picks, nxt = [], 0.0
    for f in frames:
        if f.t + 0.5 / fps >= nxt:
            picks.append(f)
            nxt += EVERY_S
    imgs = read_frames(d / "clip.mp4", {f.i for f in picks})
    font, small = ImageFont.load_default(size=18), ImageFont.load_default(size=16)
    cells = []
    for f in picks:
        im = imgs[f.i]
        sx, sy = TW / im.width, TH / im.height
        im = im.resize((TW, TH))
        dr = ImageDraw.Draw(im)
        for b in f.boxes:
            col = COLOURS[(b.tid or 0) % len(COLOURS)]
            dr.rectangle([b.x0 * sx, b.y0 * sy, b.x1 * sx, b.y1 * sy], outline=col, width=3)
            dr.text((b.x0 * sx + 3, b.y0 * sy + 2), "?" if b.tid is None else str(b.tid), fill=col, font=font,
                    stroke_width=2, stroke_fill="black")
        cell = Image.new("RGB", (TW, TH + 22), "black")
        cell.paste(im, (0, 0))
        ImageDraw.Draw(cell).text((4, TH + 3), f"{f.t:.2f} s", fill="white", font=small)
        cells.append(cell)
    rows = -(-len(cells) // COLS)
    out = Image.new("RGB", (COLS * TW, rows * (TH + 22)), "black")
    for k, c in enumerate(cells):
        r, col = divmod(k, COLS)
        out.paste(c, (col * TW, r * (TH + 22)))
    dest = dest or d / "contact_sheet.jpg"
    out.save(dest, quality=85)
    return dest


def piece_table(cid: str) -> list[str]:
    ps = pieces(read_tracks(DATA / cid / "tracks_bytetrack.jsonl"))
    lines = [f"{'id':>4} {'from':>6} {'to':>6} {'boxes':>5}  mean conf"]
    for tid, p in ps.items():
        conf = sum(b.conf for _, b in p.seen) / len(p.seen)
        lines.append(f"{tid:>4} {p.start:6.2f} {p.end:6.2f} {len(p.seen):5d}  {conf:.2f}")
    return lines
