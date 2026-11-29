"""Save: the images the model saw for every yes look, captioned, plus one contact strip."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CAPTION_H = 28
STRIP_COLS, STRIP_W, STRIP_MAX = 6, 256, 36


def evidence_name(event_no: int, t: float, p: float) -> str:
    return f"e{event_no:02d}_t{t:07.2f}_p{p:.2f}.jpg"


def _font(size: int):
    return ImageFont.load_default(size=size)


def captioned(image: Path, text: str) -> Image.Image:
    with Image.open(image) as im:
        im = im.convert("RGB")
        out = Image.new("RGB", (im.width, im.height + CAPTION_H), "black")
        out.paste(im, (0, 0))
    ImageDraw.Draw(out).text((8, im.height + 5), text, fill="white", font=_font(16))
    return out


def save(yes_looks: list[dict], out_dir: Path, model_label: str) -> list[str]:
    """yes_looks: [{"time_s", "p_yes", "event", "image", "frame_times"}]. Returns file names, in time order."""
    out_dir.mkdir(parents=True, exist_ok=True)
    names, thumbs = [], []
    for lk in yes_looks:
        span = lk["frame_times"]
        when = f"{span[0]:.2f}-{span[-1]:.2f} s" if len(span) > 1 else f"{lk['time_s']:.2f} s"
        text = f"event {lk['event']}  |  {when}  |  P(yes) {lk['p_yes']:.2f}  |  {model_label}"
        img = captioned(Path(lk["image"]), text)
        name = evidence_name(lk["event"], lk["time_s"], lk["p_yes"])
        img.save(out_dir / name, quality=90)
        names.append(name)
        thumbs.append((Path(lk["image"]), f"e{lk['event']} {lk['time_s']:.2f}s P{lk['p_yes']:.2f}"))
    if thumbs:
        _strip(thumbs, out_dir / "strip.jpg")
    return names


def _strip(items: list[tuple[Path, str]], dest: Path) -> None:
    """Thumbnails of the yes looks (at most STRIP_MAX, evenly spaced, first and last kept), captioned after resizing."""
    if len(items) > STRIP_MAX:
        step = (len(items) - 1) / (STRIP_MAX - 1)
        items = [items[round(i * step)] for i in range(STRIP_MAX)]
    thumbs = []
    for path, text in items:
        with Image.open(path) as im:
            im = im.convert("RGB")
            t = im.resize((STRIP_W, round(im.height * STRIP_W / im.width)))
        cap = Image.new("RGB", (STRIP_W, t.height + 20), "black")
        cap.paste(t, (0, 0))
        ImageDraw.Draw(cap).text((4, t.height + 3), text, fill="white", font=_font(13))
        thumbs.append(cap)
    h = max(t.height for t in thumbs)
    cols = min(STRIP_COLS, len(thumbs))
    rows = -(-len(thumbs) // cols)
    sheet = Image.new("RGB", (cols * STRIP_W, rows * h), "black")
    for i, t in enumerate(thumbs):
        r, c = divmod(i, cols)
        sheet.paste(t, (c * STRIP_W, r * h))
    sheet.save(dest, quality=85)
