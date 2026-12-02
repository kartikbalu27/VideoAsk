"""Run the person detector with each tracker on a clip: data/reid/<clip>/tracks_<name>.jsonl (+ .meta.json).

The same detector (configs/reid.yaml) feeds every tracker. Track files are committed, so labelling, every method
and `reid evaluate` work from the same boxes and never re-run tracking.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from video_ask.config import ROOT
from video_ask.looks import probe

from .data import DATA, config


def _device() -> str:
    import torch

    return "mps" if torch.backends.mps.is_available() else "cpu"


def track(video: Path, name: str, out: Path) -> dict:
    """Run tracker `name` over every frame of `video`; write `out` and `out`.meta.json."""
    try:
        import ultralytics
        from ultralytics import YOLO
    except ImportError:
        raise SystemExit("tracking needs the detector: pip install -e '.[crop]'") from None
    cfg = config()
    det, spec = cfg["detector"], cfg["trackers"][name]
    tracker = str(ROOT / spec) if spec.startswith("configs/") else spec
    weights = ROOT / det["weights"]
    if not weights.exists():
        raise SystemExit(f"detector weights not found: {weights}")
    info = probe(video)
    model = YOLO(str(weights))  # a fresh model per run: tracker state lives on the model
    device = _device()
    t0 = time.perf_counter()
    n = 0
    with open(out, "w") as f:
        for i, r in enumerate(model.track(source=str(video), stream=True, persist=True, tracker=tracker, classes=[0],
                                          conf=det["conf"], imgsz=det["imgsz"], device=device, verbose=False)):
            boxes = []
            b = r.boxes
            if b is not None and len(b):
                ids = b.id.cpu().numpy() if b.id is not None else [None] * len(b)
                for xyxy, c, tid in zip(b.xyxy.cpu().numpy(), b.conf.cpu().numpy(), ids):
                    boxes.append([round(float(v), 1) for v in xyxy] + [round(float(c), 3),
                                                                        None if tid is None else int(tid)])
            f.write(json.dumps({"i": i, "t": round(i / info.fps, 4), "boxes": boxes}) + "\n")
            n = i + 1
    meta = {"video": video.name, "frames": n, "fps": info.fps, "width": info.width, "height": info.height,
            "tracker": spec, "detector": det, "device": device, "ultralytics": ultralytics.__version__,
            "seconds": round(time.perf_counter() - t0, 1)}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    return meta


def track_clips(clip_ids: list[str], names: list[str] | None = None, redo: bool = False) -> None:
    names = names or list(config()["trackers"])
    for cid in clip_ids:
        video = DATA / cid / "clip.mp4"
        if not video.exists():
            print(f"  {cid}: no clip.mp4, skipped")
            continue
        for name in names:
            out = DATA / cid / f"tracks_{name}.jsonl"
            if out.exists() and not redo:
                print(f"  {cid} {name}: already tracked")
                continue
            m = track(video, name, out)
            print(f"  {cid} {name}: {m['frames']} frames in {m['seconds']} s")
