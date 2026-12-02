"""The pictures Jev is shown, and the cached Jev judge.

Views (configs/reid.yaml has the matching prompts):
  crop    left: a cut-out of the person before they disappeared; right: a cut-out of whoever showed up
  whole   left and right: the whole frame (512x384, the Part 1 resize) with that person in a red box
  multi   2x2: three cut-outs from before (first, middle and last view of the earlier person), bottom-right: after
Cut-outs use Part 1's crop rule (video_ask.crop.crop_box: padded, 4:3, at least 128 px wide) on the full-size
frame, resized to 512x384. "Before" is the last box of the candidate; "after" is the first box of the new piece.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw

from video_ask.cache import Cache, key
from video_ask.config import CACHE, FRAME_SIZE
from video_ask.crop import crop_box
from video_ask.looks import probe

from .data import Box, Frame, Piece

VIEWS = ("crop", "whole", "multi")
RED = (230, 30, 30)


def read_frames(video: Path, indices: set[int]) -> dict[int, Image.Image]:
    """The full-size frames with these indices, in one pass over the video."""
    info = probe(video)
    w, h = info.width, info.height
    size = w * h * 3
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-an", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out, i, last = {}, 0, max(indices, default=-1)
    assert proc.stdout is not None
    while i <= last:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        if i in indices:
            out[i] = Image.fromarray(np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy())
        i += 1
    proc.stdout.close()
    proc.kill()
    proc.wait()
    return out


def cutout(frame: Image.Image, b: Box) -> Image.Image:
    return frame.crop(crop_box([b.x0, b.y0, b.x1, b.y1, b.conf], frame.width, frame.height)).resize(
        FRAME_SIZE, Image.LANCZOS)


def marked(frame: Image.Image, b: Box) -> Image.Image:
    im = frame.resize(FRAME_SIZE, Image.LANCZOS)
    sx, sy = FRAME_SIZE[0] / frame.width, FRAME_SIZE[1] / frame.height
    ImageDraw.Draw(im).rectangle([b.x0 * sx, b.y0 * sy, b.x1 * sx, b.y1 * sy], outline=RED, width=4)
    return im


def _grid(tiles: list[Image.Image], cols: int) -> Image.Image:
    w, h = FRAME_SIZE
    rows = -(-len(tiles) // cols)
    canvas = Image.new("RGB", (cols * w, rows * h))
    for k, t in enumerate(tiles):
        r, c = divmod(k, cols)
        canvas.paste(t, (c * w, r * h))
    return canvas


def views_needed(view: str, before: list[Piece], after: Piece) -> list[tuple[Frame, Box]]:
    """The (frame, box) pairs the view uses: before view(s) first, then the after view."""
    seen = [x for p in before for x in p.seen]
    if view == "multi":
        picks = [seen[0], seen[len(seen) // 2], seen[-1]]
    else:
        picks = [seen[-1]]
    return picks + [after.seen[0]]


def build(view: str, before: list[Piece], after: Piece, frames: dict[int, Image.Image]) -> Image.Image:
    picks = views_needed(view, before, after)
    if view == "whole":
        return _grid([marked(frames[f.i], b) for f, b in picks], 2)
    tiles = [cutout(frames[f.i], b) for f, b in picks]
    return _grid(tiles, 2)


class JevJudge:
    """compare(candidate pieces, new piece) -> P(same) via Jev, with the Part 1 answer cache.
    Frames are read from the video as they're needed and kept for the rest of the clip."""

    def __init__(self, video: Path, view: str, prompt: str, model_id: str, price: float, out_dir: Path,
                 call: Callable[[Path, str, str], dict] | None = None, cache_path: Path = CACHE,
                 max_requests: int = 300, dry_run: bool = False, retries: int = 1):
        if view not in VIEWS:
            raise SystemExit(f"view must be one of {VIEWS}")
        self.video, self.view, self.prompt, self.model_id, self.price = video, view, prompt, model_id, price
        self.out_dir, self.call, self.cache = out_dir, call, Cache(cache_path)
        self.max_requests, self.dry_run, self.retries = max_requests, dry_run, retries
        self.frames: dict[int, Image.Image] = {}
        self.new_calls = self.failed = 0
        self.cost = 0.0
        self.log: list[dict] = []

    def __call__(self, before: list[Piece], after: Piece) -> float | None:
        need = {f.i for f, _ in views_needed(self.view, before, after)} - set(self.frames)
        if need:
            self.frames |= read_frames(self.video, need)
        last_f = before[-1].seen[-1][0]
        img_path = self.out_dir / f"{self.view}_f{last_f.i}-t{before[-1].tid}_f{after.seen[0][0].i}-t{after.tid}.jpg"
        self.out_dir.mkdir(parents=True, exist_ok=True)
        build(self.view, before, after, self.frames).save(img_path, quality=95)
        k = key(self.model_id, img_path, self.prompt)
        ans = self.cache.get(k)
        if ans is None:
            if self.dry_run:
                self.new_calls += 1
                self.log.append({"image": img_path, "p_same": None, "cached": False})
                return None
            if self.new_calls >= self.max_requests:
                raise SystemExit(f"stopped: request cap of {self.max_requests} reached. Re-run to continue; "
                                 "answers so far are cached.")
            if self.call is None:
                from video_ask.config import load_env
                from video_ask.models import get

                load_env()
                self.call = get("jev")
            self.new_calls += 1
            for attempt in range(self.retries + 1):
                try:
                    ans = self.call(img_path, self.prompt, self.model_id)
                    break
                except Exception:  # noqa: BLE001  recorded; a re-run retries it
                    if attempt < self.retries:
                        time.sleep(10 * (attempt + 1))
            if ans is None:
                self.failed += 1
                self.log.append({"image": img_path, "p_same": None, "cached": False})
                return None
            self.cache.put(k, ans)
            self.cost += (ans.get("in_tokens") or 0) * self.price / 1e6
        p = ans.get("p_yes")
        self.log.append({"image": img_path, "p_same": p, "cached": True})
        return p
