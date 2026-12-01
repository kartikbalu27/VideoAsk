"""Look: one frame every --every seconds, and the tiled image shown to the model when --frames is 2 or 4.

Frames are picked exactly as in Weeks 2-4: frame number round(t * fps), plain resize of the whole frame to
512x384, JPEG quality 95. The video is streamed through ffmpeg, so long videos don't need to fit in memory.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .config import FRAME_SIZE

LAYOUT = {1: (1, 1), 2: (1, 2), 4: (2, 2)}  # frames -> (rows, cols)


@dataclass
class VideoInfo:
    fps: float
    avg_fps: float
    width: int
    height: int

    @property
    def variable_rate(self) -> bool:
        return abs(self.fps - self.avg_fps) > 0.01 * self.fps


def _rate(txt: str) -> float:
    num, _, den = txt.partition("/")
    return float(num) / float(den or 1) if float(den or 1) else 0.0


def probe(video: Path) -> VideoInfo:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate,avg_frame_rate,width,height", "-of", "default=nw=1", str(video)],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"can't read video {video}: {out.stderr.strip()[:200]}")
    kv = dict(line.split("=", 1) for line in out.stdout.split())
    fps = _rate(kv["r_frame_rate"])
    return VideoInfo(fps=fps, avg_fps=_rate(kv.get("avg_frame_rate", "0/1")) or fps,
                     width=int(kv["width"]), height=int(kv["height"]))


def look_time(k: int, every: float) -> float:
    return round(k * every, 3)


def frame_index(t: float, fps: float) -> int:
    """Frame shown at time t: round(t * fps), the same rule as Weeks 2-4."""
    return round(t * fps)


def frame_name(t: float) -> str:
    return f"t{t:07.2f}.jpg"


def extract_frames(video: Path, out_dir: Path, every: float, full_size: bool = False) -> list[tuple[float, Path]]:
    """Stream the video and save the frame at each look time. Returns [(time_s, path)] in time order.
    full_size: keep the video's own resolution (for --crop person) instead of the 512x384 resize."""
    info = probe(video)
    w, h = (info.width, info.height) if full_size else FRAME_SIZE
    size = w * h * 3
    out_dir.mkdir(parents=True, exist_ok=True)
    scale = [] if full_size else ["-vf", f"scale={w}:{h}"]
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-an", *scale,
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)
    saved: list[tuple[float, Path]] = []
    k, idx = 0, 0
    assert proc.stdout is not None
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        # Several look times can map to the same frame when --every is shorter than one frame.
        while frame_index(look_time(k, every), info.fps) == idx:
            t = look_time(k, every)
            p = out_dir / frame_name(t)
            Image.fromarray(np.frombuffer(buf, np.uint8).reshape(h, w, 3)).save(p, quality=95)
            saved.append((t, p))
            k += 1
        idx += 1
    proc.stdout.close()
    if proc.wait() != 0 and not saved:
        raise SystemExit(f"ffmpeg could not decode {video}")
    if not saved:
        raise SystemExit(f"no frames found in {video}")
    return saved


def tile(paths: list[Path]) -> Image.Image:
    """Tile 1, 2 or 4 frames (oldest first) at full 512x384 each: 1x1, 1x2 or 2x2, left to right then down."""
    rows, cols = LAYOUT[len(paths)]
    w, h = FRAME_SIZE
    canvas = Image.new("RGB", (cols * w, rows * h))
    for i, p in enumerate(paths):
        r, c = divmod(i, cols)
        with Image.open(p) as im:
            canvas.paste(im.convert("RGB").resize(FRAME_SIZE), (c * w, r * h))
    return canvas


def build_looks(frames: list[tuple[float, Path]], n: int, out_dir: Path) -> list[tuple[float, Path, list[float]]]:
    """For each look time, the image the model is shown, and the frame times in it.

    n = 1: the frame itself. n = 2 or 4: that frame and the n-1 looks before it, tiled in time order.
    At the start of the video, where fewer earlier looks exist, the earliest frame is repeated.
    """
    if n not in LAYOUT:
        raise SystemExit(f"--frames must be one of {sorted(LAYOUT)}")
    if n == 1:
        return [(t, p, [t]) for t, p in frames]
    out_dir.mkdir(parents=True, exist_ok=True)
    looks = []
    for i, (t, _) in enumerate(frames):
        picks = [frames[max(0, j)] for j in range(i - n + 1, i + 1)]
        dest = out_dir / f"t{t:07.2f}_x{n}.jpg"
        tile([p for _, p in picks]).save(dest, quality=95)
        looks.append((t, dest, [pt for pt, _ in picks]))
    return looks
