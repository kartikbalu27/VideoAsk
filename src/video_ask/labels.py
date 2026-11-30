"""Clips, questions and labels.

data/clips.csv lists every test clip and the question(s) it is asked. data/<clip_id>/labels.csv has one row
per interval for those questions:
  question_id, kind, start_s, end_s, checked, notes
  kind     yes      the answer is "yes" from start_s to end_s
           unclear  left out of scoring (e.g. during a fall, before the person is down)
  checked  user     checked by the user
           drafter  drafted from the contact sheet and not flagged as uncertain, so not checked by the user
Any time not covered by a row is "no". A clip with only the header row is "no" throughout.
"""

from __future__ import annotations

import csv
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import CONFIGS, ROOT

DATA = ROOT / "data"
LABEL_COLUMNS = ["question_id", "kind", "start_s", "end_s", "checked", "notes"]
KINDS = ("yes", "unclear")
CHECKED = ("user", "drafter")


@dataclass
class Interval:
    question_id: str
    kind: str
    start_s: float
    end_s: float
    checked: str
    notes: str


def questions() -> dict[str, dict]:
    return yaml.safe_load((CONFIGS / "questions.yaml").read_text())


def clips(data: Path = DATA) -> list[dict]:
    rows = list(csv.DictReader(open(data / "clips.csv")))
    for r in rows:
        r["questions"] = [q for q in r["questions"].split(";") if q]
    return rows


def read_labels(clip_id: str, data: Path = DATA) -> list[Interval]:
    with open(data / clip_id / "labels.csv") as f:
        return [Interval(r["question_id"], r["kind"], float(r["start_s"]), float(r["end_s"]), r["checked"],
                         r.get("notes", "")) for r in csv.DictReader(f)]


def duration(video: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def check(data: Path = DATA) -> tuple[bool, list[str]]:
    """Validate the manifest, clips and labels. Returns (all ok, report lines)."""
    qs = questions()
    lines, ok_all = [], True
    seen = set()
    for c in clips(data):
        cid, problems, waiting = c["clip_id"], [], None
        if cid in seen:
            problems.append("listed twice in clips.csv")
        seen.add(cid)
        for q in c["questions"]:
            if q not in qs:
                problems.append(f"unknown question {q!r}")
        if not c["questions"]:
            problems.append("no question")
        video, lab = data / cid / "clip.mp4", data / cid / "labels.csv"
        if not video.exists():
            waiting = "clip not imported yet"
        elif not lab.exists():
            waiting = "no labels yet"
        else:
            try:
                header = next(csv.reader(open(lab)), [])
                if header != LABEL_COLUMNS:
                    raise ValueError(f"header should be {','.join(LABEL_COLUMNS)}")
                rows = read_labels(cid, data)
            except (ValueError, KeyError) as e:
                problems.append(f"labels.csv: {e}")
                rows = []
            dur = duration(video)
            for i, r in enumerate(rows, 2):
                where = f"labels.csv line {i}"
                if r.question_id not in c["questions"]:
                    problems.append(f"{where}: question {r.question_id!r} isn't asked of this clip")
                if r.kind not in KINDS:
                    problems.append(f"{where}: kind must be one of {KINDS}")
                if r.checked not in CHECKED:
                    problems.append(f"{where}: checked must be one of {CHECKED} (got {r.checked!r})")
                if not 0 <= r.start_s < r.end_s <= dur + 0.05:
                    problems.append(f"{where}: times {r.start_s}-{r.end_s} must satisfy 0 <= start < end <= {dur:.2f}")
                if r.kind == "unclear" and not r.notes.strip():
                    problems.append(f"{where}: an unclear row needs a note saying why")
            for q in c["questions"]:
                qr = sorted((r for r in rows if r.question_id == q), key=lambda r: r.start_s)
                for a, b in zip(qr, qr[1:]):
                    if b.start_s < a.end_s:
                        problems.append(f"{q}: rows {a.start_s}-{a.end_s} and {b.start_s}-{b.end_s} overlap")
            if c["lookalike"] == "yes" and any(r.kind == "yes" for r in rows):
                problems.append("marked as a look-alike 'no' clip but has a 'yes' row")
        if problems:
            ok_all = False
            lines += [f"FAIL {cid}: {p}" for p in problems]
        elif waiting:
            ok_all = False
            lines.append(f"WAIT {cid}: {waiting}")
        else:
            rows = read_labels(cid, data)
            yes = sum(r.kind == "yes" for r in rows)
            user = sum(r.checked == "user" for r in rows)
            lines.append(f"ok   {cid}: {yes} yes, {len(rows) - yes} unclear rows; {user}/{len(rows)} checked by user")
    return ok_all, lines
