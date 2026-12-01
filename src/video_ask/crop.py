"""Cut out the person (--crop person): find each person in a frame and show the model only that person.

For each look time:
  1. A person detector (YOLO11n-pose, the model Week 4 used, person boxes only) runs on the frame at the
     video's own resolution, so small, distant people aren't shrunk away before detection.
  2. Each person's box (at most MAX_PEOPLE, most confident first) gets PAD of its size added on every side, is
     widened or heightened to 4:3, and is cut from the full-resolution frame. The crop is at least MIN_CROP_W
     wide, so a tiny person isn't blown up into pure blur. Areas outside the frame are filled black.
  3. The crop is resized to 512x384, the same size as a whole-frame look, and asked the same question.

The look's P(yes) is the highest over its people ("is ANYONE ..."). A look where nobody is found scores 0
(and the timeline's `people` column is 0), so detector misses show up as misses, not as hidden fallbacks.

Boxes are cached in runs/person_boxes.jsonl (keyed by detector + frame), so re-runs and `video-ask evaluate` give
the same crops, and therefore the same answer-cache keys, without running the detector again.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

from .config import FRAME_SIZE, ROOT

MODEL_PATH = ROOT / "models" / "yolo11n-pose.pt"
CONF = 0.25          # Week 4's detector threshold
IMGSZ = 1280         # the clips' own width; Week 4 used 640, which loses people ~25 px tall
MAX_PEOPLE = 5
PAD = 0.2            # 20% of the box's width / height on each side
MIN_CROP_W = 128     # native pixels; at most 4x enlargement to 512 wide
ASPECT = FRAME_SIZE[0] / FRAME_SIZE[1]
DETECTOR = f"yolo11n-pose|conf{CONF}|imgsz{IMGSZ}|cpu"

Box = list[float]  # [x0, y0, x1, y1, conf] in the frame's own pixels

_model = None


def _detect(path: Path) -> list[Box]:
    """Run the detector on one frame (no cache). Replaced by a fake in the tests."""
    global _model
    if _model is None:
        try:
            from ultralytics import YOLO
        except ImportError:
            raise SystemExit("--crop person needs the detector: pip install -e '.[crop]'") from None
        if not MODEL_PATH.exists():
            raise SystemExit(f"detector weights not found: {MODEL_PATH} (copy week4/models/yolo11n-pose.pt there)")
        _model = YOLO(str(MODEL_PATH))
    r = _model.predict(str(path), classes=[0], conf=CONF, imgsz=IMGSZ, device="cpu", verbose=False)[0]
    if r.boxes is None or len(r.boxes) == 0:
        return []
    xyxy, conf = r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()
    return [[round(float(v), 1) for v in b] + [round(float(c), 3)] for b, c in zip(xyxy, conf)]


class BoxCache:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict[str, list[Box]] = {}
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.data[rec["key"]] = rec["boxes"]

    @staticmethod
    def key(frame: Path) -> str:
        return hashlib.sha256(DETECTOR.encode() + b"|" + frame.read_bytes()).hexdigest()

    def boxes(self, frame: Path) -> list[Box]:
        k = self.key(frame)
        if k not in self.data:
            self.data[k] = _detect(frame)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a") as f:
                f.write(json.dumps({"key": k, "detector": DETECTOR, "boxes": self.data[k]}) + "\n")
        return self.data[k]


def crop_box(box: Box, img_w: int, img_h: int) -> tuple[int, int, int, int]:
    """The 4:3 region cut out around one person box: padded, widened to 4:3, at least MIN_CROP_W wide, and
    shifted to stay inside the frame where it fits."""
    x0, y0, x1, y1 = box[:4]
    w, h = (x1 - x0) * (1 + 2 * PAD), (y1 - y0) * (1 + 2 * PAD)
    w = max(w, h * ASPECT, MIN_CROP_W)
    h = w / ASPECT
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def place(c, size, limit):
        start = c - size / 2
        if size <= limit:
            start = min(max(start, 0), limit - size)
        return round(start)

    left, top = place(cx, w, img_w), place(cy, h, img_h)
    return left, top, left + round(w), top + round(h)


def crop_name(t: float, i: int) -> str:
    return f"t{t:07.2f}_person{i + 1}.jpg"


def build_looks(frames: list[tuple[float, Path]], out_dir: Path, box_cache: Path
                ) -> tuple[list[tuple[float, list[Path], list[float]]], dict[str, list[Box]]]:
    """For each look time, the person crops shown to the model (possibly none), and every frame's boxes."""
    cache = BoxCache(box_cache)
    out_dir.mkdir(parents=True, exist_ok=True)
    looks, people = [], {}
    for t, frame in frames:
        boxes = sorted(cache.boxes(frame), key=lambda b: -b[4])[:MAX_PEOPLE]
        people[f"{t:g}"] = boxes
        crops = []
        with Image.open(frame) as im:
            im = im.convert("RGB")
            for i, b in enumerate(boxes):
                dest = out_dir / crop_name(t, i)
                im.crop(crop_box(b, im.width, im.height)).resize(FRAME_SIZE, Image.LANCZOS).save(dest, quality=95)
                crops.append(dest)
        looks.append((t, crops, [t]))
    return looks, people
