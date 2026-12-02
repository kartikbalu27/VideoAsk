"""Clips, track files, track pieces and identity labels for Part 2.

data/reid/clips.csv               clip_id, kind (easy | lookalike | long_gap | fall), people, events, notes
data/reid/<clip>/clip.mp4         the video (git-ignored)
data/reid/<clip>/tracks_<name>.jsonl   one line per frame: {"i": frame index, "t": seconds,
                                       "boxes": [[x0, y0, x1, y1, conf, track_id or null], ...]}
data/reid/<clip>/people.csv       who each ByteTrack piece is:
    track_id, from_s, to_s, person, event, checked, notes
    person   A, B, C ... (the same letter = the same person within this clip), or `unclear`
    event    why this piece starts: start (in view when the clip starts), enters (walks in for the first time),
             behind (comes out from behind something), passing (after passing someone), returns (comes back
             into the frame), fall (after a fall), swap (ByteTrack switched to this person mid-piece), other
    checked  user | drafter
  A piece is split into several rows only if ByteTrack swapped people in the middle of it.

A *piece* is one ByteTrack ID's stretch on screen. A *segment* is one labelled row: a piece, or part of one.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from video_ask.config import ROOT

DATA = ROOT / "data" / "reid"
OUT = ROOT / "out" / "reid"
KINDS = ("easy", "lookalike", "long_gap", "fall")
LABEL_COLUMNS = ["track_id", "from_s", "to_s", "person", "event", "checked", "notes"]
EVENTS = ("start", "enters", "behind", "passing", "returns", "fall", "swap", "other")
CHECKED = ("user", "drafter")
EDGE_S = 0.15  # a row may start/end this far from its piece's first/last box (frame rounding)


def config() -> dict:
    return yaml.safe_load((ROOT / "configs" / "reid.yaml").read_text())


@dataclass
class Box:
    x0: float
    y0: float
    x1: float
    y1: float
    conf: float
    tid: int | None

    @property
    def h(self) -> float:
        return self.y1 - self.y0

    @property
    def centre(self) -> tuple[float, float]:
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2

    def iou(self, o: "Box") -> float:
        iw = max(0.0, min(self.x1, o.x1) - max(self.x0, o.x0))
        ih = max(0.0, min(self.y1, o.y1) - max(self.y0, o.y0))
        inter = iw * ih
        union = (self.x1 - self.x0) * self.h + (o.x1 - o.x0) * o.h - inter
        return inter / union if union > 0 else 0.0


@dataclass
class Frame:
    i: int
    t: float
    boxes: list[Box]


@dataclass
class Piece:
    tid: int
    seen: list[tuple[Frame, Box]] = field(default_factory=list)  # in time order

    @property
    def start(self) -> float:
        return self.seen[0][0].t

    @property
    def end(self) -> float:
        return self.seen[-1][0].t


@dataclass
class Segment:
    tid: int
    start: float
    end: float
    person: str
    event: str
    checked: str
    notes: str

    @property
    def sid(self) -> str:
        return f"{self.tid}@{self.start:g}"


def clips() -> list[dict]:
    path = DATA / "clips.csv"
    return list(csv.DictReader(open(path))) if path.exists() else []


def read_tracks(path: Path) -> list[Frame]:
    frames = []
    for line in path.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            frames.append(Frame(r["i"], r["t"], [Box(*b[:5], None if b[5] is None else int(b[5])) for b in r["boxes"]]))
    return frames


def pieces(frames: list[Frame]) -> dict[int, Piece]:
    out: dict[int, Piece] = {}
    for f in frames:
        for b in f.boxes:
            if b.tid is not None:
                out.setdefault(b.tid, Piece(b.tid)).seen.append((f, b))
    return dict(sorted(out.items(), key=lambda kv: kv[1].start))


def read_people(path: Path) -> list[Segment]:
    with open(path) as f:
        return [Segment(int(r["track_id"]), float(r["from_s"]), float(r["to_s"]), r["person"].strip(),
                        r["event"].strip(), r["checked"].strip(), r.get("notes", "")) for r in csv.DictReader(f)]


def check_clip(cid: str, data: Path = DATA) -> tuple[str, list[str]]:
    """('ok' | 'wait' | 'fail', messages) for one clip's labels against its ByteTrack pieces."""
    d = data / cid
    if not (d / "clip.mp4").exists():
        return "wait", ["clip not imported yet"]
    if not (d / "tracks_bytetrack.jsonl").exists():
        return "wait", ["not tracked yet (reid track)"]
    if not (d / "people.csv").exists():
        return "wait", ["no people.csv yet"]
    problems = []
    header = next(csv.reader(open(d / "people.csv")), [])
    if header != LABEL_COLUMNS:
        return "fail", [f"people.csv header should be {','.join(LABEL_COLUMNS)}"]
    segs = read_people(d / "people.csv")
    ps = pieces(read_tracks(d / "tracks_bytetrack.jsonl"))
    for i, s in enumerate(segs, 2):
        where = f"people.csv line {i}"
        if s.tid not in ps:
            problems.append(f"{where}: no ByteTrack piece {s.tid}")
        if not s.person or (s.person != "unclear" and not (s.person.isalpha() and s.person.isupper())):
            problems.append(f"{where}: person must be a capital letter (A, B, ...) or 'unclear'")
        if s.event not in EVENTS:
            problems.append(f"{where}: event must be one of {EVENTS}")
        if s.checked not in CHECKED:
            problems.append(f"{where}: checked must be one of {CHECKED}")
        if s.person == "unclear" and not s.notes.strip():
            problems.append(f"{where}: an unclear row needs a note saying why")
        if s.start >= s.end and not (s.tid in ps and len(ps[s.tid].seen) == 1):
            problems.append(f"{where}: from_s must be before to_s")
    for tid, p in ps.items():
        rows = sorted((s for s in segs if s.tid == tid), key=lambda s: s.start)
        if not rows:
            problems.append(f"piece {tid} ({p.start:.2f}-{p.end:.2f} s) has no row")
            continue
        if abs(rows[0].start - p.start) > EDGE_S or abs(rows[-1].end - p.end) > EDGE_S:
            problems.append(f"piece {tid}: rows cover {rows[0].start}-{rows[-1].end} s but the piece runs "
                            f"{p.start:.2f}-{p.end:.2f} s")
        for a, b in zip(rows, rows[1:]):
            if b.start < a.end or b.start - a.end > EDGE_S:
                problems.append(f"piece {tid}: rows {a.start}-{a.end} and {b.start}-{b.end} must meet")
            if a.person == b.person:
                problems.append(f"piece {tid}: two rows in a row for {a.person}; split only where the person changes")
    if problems:
        return "fail", problems
    people = sorted({s.person for s in segs if s.person != "unclear"})
    user = sum(s.checked == "user" for s in segs)
    return "ok", [f"{len(ps)} pieces, people {''.join(people)}, {user}/{len(segs)} rows checked by user"]


def check(data: Path = DATA) -> tuple[bool, list[str]]:
    rows = clips() if data == DATA else list(csv.DictReader(open(data / "clips.csv")))
    if not rows:
        return False, ["WAIT no clips in data/reid/clips.csv yet"]
    ok, lines, seen = True, [], set()
    for c in rows:
        cid = c["clip_id"]
        status, msgs = check_clip(cid, data)
        if cid in seen:
            status, msgs = "fail", ["listed twice in clips.csv"]
        if c["kind"] not in KINDS:
            status, msgs = "fail", msgs + [f"kind must be one of {KINDS}"]
        seen.add(cid)
        ok &= status == "ok"
        tag = {"ok": "ok  ", "wait": "WAIT", "fail": "FAIL"}[status]
        lines += [f"{tag} {cid}: {m}" for m in msgs]
    return ok, lines
