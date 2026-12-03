"""Step 2, the easy-case gate: can Jev tell the same person from a different one on the easy clips?

For every reappearance in an easy clip (a labelled segment whose person was seen in an earlier segment):
  same       the last N views of the person before they disappeared  x  the first N views after they came back
  different  N views of the *other* person, at the same moments as the "before" views  x  the same N "after" views
Views are SPACING_S apart and skip any view whose cut-out holds more than MAX_OTHER_IN of another confident
person's box: the prompt says each picture shows one person, and the gate asks whether Jev can recognise someone,
not which of two people it's meant to look at. (Added after looking at the pictures, before any Jev result: in e2
the two walk side by side from 2.5 to 4.6 s, and each one's cut-out is mostly the other.) Every pair is two
cut-outs side by side (the baseline `crop` view), left = before.

The pass rule was fixed in the plan before any result was seen (PASS_RULE below). Pairs from one reappearance are
correlated, so the report also gives each clip on its own.
"""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import dataclass

from .data import DATA, OUT, Box, Frame, Piece, Segment, clips, config, read_people, read_tracks

N_VIEWS = 5
SPACING_S = 0.25
MAX_OTHER_IN = 0.25  # skip a view if its cut-out holds more than this share of another person's box
OTHER_MIN_CONF = 0.5  # ... counting only confident boxes (e3's racking false-boxes are 0.3)
PASS_RULE = {"cutoff": 0.5, "same_min": 0.90, "diff_min": 0.90, "high": 0.7, "diff_high_max": 2,
             "clip_min": 0.80}
REPORT = DATA.parent.parent / "reports" / "part2_gate.md"
RESULTS = DATA.parent.parent / "reports" / "part2_gate.csv"
FAILURES = DATA.parent.parent / "reports" / "failures" / "part2_gate"


@dataclass
class Pair:
    clip: str
    kind: str                     # same | different
    before: tuple[Frame, Box]     # left picture
    after: tuple[Frame, Box]      # right picture
    who: str                      # e.g. "A then A" or "B then A"
    p_same: float | None = None
    image: str = ""

    def right(self, cutoff: float) -> bool | None:
        if self.p_same is None:
            return None
        return (self.p_same >= cutoff) == (self.kind == "same")


def _views(seen: list[tuple[Frame, Box]], from_end: bool, n: int = N_VIEWS, spacing: float = SPACING_S):
    """n views spaced `spacing` s apart, counted back from the last view (from_end) or on from the first."""
    order = list(reversed(seen)) if from_end else list(seen)
    out, nxt = [], None
    for f, b in order:
        if nxt is None or (f.t <= nxt + 1e-6 if from_end else f.t >= nxt - 1e-6):
            out.append((f, b))
            nxt = f.t - spacing if from_end else f.t + spacing
            if len(out) == n:
                break
    return list(reversed(out)) if from_end else out


def crowded(f: Frame, b: Box, size: tuple[int, int]) -> float:
    """The largest share of another confident person's box that falls inside b's cut-out."""
    from video_ask.crop import crop_box

    x0, y0, x1, y1 = crop_box([b.x0, b.y0, b.x1, b.y1, b.conf], *size)
    best = 0.0
    for o in f.boxes:
        if o is b or o.tid == b.tid or o.conf < OTHER_MIN_CONF:
            continue
        inter = max(0.0, min(x1, o.x1) - max(x0, o.x0)) * max(0.0, min(y1, o.y1) - max(y0, o.y0))
        area = (o.x1 - o.x0) * o.h
        best = max(best, inter / area if area > 0 else 0.0)
    return best


def _seen(frames: list[Frame], seg: Segment, size: tuple[int, int] | None = None) -> list[tuple[Frame, Box]]:
    """seg's views; with a frame size, only those whose cut-out shows nobody else."""
    return [(f, b) for f in frames for b in f.boxes if b.tid == seg.tid and seg.start - 1e-6 <= f.t <= seg.end + 1e-6
            and (size is None or crowded(f, b, size) <= MAX_OTHER_IN)]


def pairs_for_clip(cid: str, data=DATA) -> list[Pair]:
    frames = read_tracks(data / cid / "tracks_bytetrack.jsonl")
    meta_path = data / cid / "tracks_bytetrack.meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"width": 1280, "height": 720}
    size = (meta["width"], meta["height"])
    segs = sorted((s for s in read_people(data / cid / "people.csv") if s.person != "unclear"),
                  key=lambda s: s.start)
    out = []
    for s in segs:
        earlier = [e for e in segs if e.person == s.person and e.end < s.start]
        if not earlier:
            continue
        prev = max(earlier, key=lambda e: e.end)
        before, after = _views(_seen(frames, prev, size), True), _views(_seen(frames, s, size), False)
        for bv in before:
            for av in after:
                out.append(Pair(cid, "same", bv, av, f"{s.person} then {s.person}"))
        others = [o for o in segs if o.person != s.person]
        for bf, _ in before:
            # the other person in the same frame; if they're not in it, their nearest view in time
            cands = [(abs(f.t - bf.t), f.i, (f, b)) for o in others for f, b in _seen(frames, o, size)]
            if not cands:
                continue
            _, _, ov = min(cands, key=lambda c: (c[0], c[1]))
            other = next(o for o in others if o.tid == ov[1].tid)
            for av in after:
                out.append(Pair(cid, "different", ov, av, f"{other.person} then {s.person}"))
    return out


def all_pairs(data=DATA) -> list[Pair]:
    ids = [c["clip_id"] for c in clips() if c["kind"] == "easy"] if data == DATA else \
        [c["clip_id"] for c in csv.DictReader(open(data / "clips.csv")) if c["kind"] == "easy"]
    return [p for cid in ids for p in pairs_for_clip(cid, data)]


def judge(pairs: list[Pair], dry_run: bool = False, max_requests: int = 300, call=None, cache_path=None,
          data=DATA, out_dir=None) -> dict:
    from .pictures import JevJudge

    cfg = config()["jev"]
    stats = {"new_calls": 0, "failed": 0, "cost": 0.0}
    by_clip: dict[str, list[Pair]] = {}
    for p in pairs:
        by_clip.setdefault(p.clip, []).append(p)
    for cid, ps in by_clip.items():
        kw = {} if cache_path is None else {"cache_path": cache_path}
        j = JevJudge(data / cid / "clip.mp4", "crop",
                     cfg["prompts"]["crop"], cfg["model_id"], cfg["price_per_m_input_tokens"],
                     (out_dir or OUT / "gate") / cid, call=call, dry_run=dry_run,
                     max_requests=max_requests - stats["new_calls"], **kw)
        for p in ps:
            p.p_same = j([Piece(p.before[1].tid or 0, [p.before])], Piece(p.after[1].tid or 0, [p.after]))
            p.image = str(j.log[-1]["image"])
        stats["new_calls"] += j.new_calls
        stats["failed"] += j.failed
        stats["cost"] += j.cost
    return stats


def verdict(pairs: list[Pair], rule: dict = PASS_RULE) -> tuple[str, list[str]]:
    """('PASS' | 'FAIL' | 'INCOMPLETE', one line per condition)."""
    if any(p.p_same is None for p in pairs):
        n = sum(p.p_same is None for p in pairs)
        return "INCOMPLETE", [f"{n} pairs have no answer (failed or not yet asked); re-run `reid gate`"]
    c = rule["cutoff"]

    def rate(ps):
        return sum(p.right(c) for p in ps) / len(ps) if ps else float("nan")

    same = [p for p in pairs if p.kind == "same"]
    diff = [p for p in pairs if p.kind == "different"]
    high = sum(p.p_same >= rule["high"] for p in diff)
    checks = [(f"same pairs right at {c}: {rate(same):.0%} (need at least {rule['same_min']:.0%})",
               rate(same) >= rule["same_min"]),
              (f"different pairs right at {c}: {rate(diff):.0%} (need at least {rule['diff_min']:.0%})",
               rate(diff) >= rule["diff_min"]),
              (f"different pairs at {rule['high']} or above: {high} (at most {rule['diff_high_max']})",
               high <= rule["diff_high_max"])]
    for cid in sorted({p.clip for p in pairs}):
        s = rate([p for p in same if p.clip == cid])
        d = rate([p for p in diff if p.clip == cid])
        checks.append((f"{cid}: same {s:.0%}, different {d:.0%} (each at least {rule['clip_min']:.0%})",
                       s >= rule["clip_min"] and d >= rule["clip_min"]))
    ok = all(x for _, x in checks)
    return ("PASS" if ok else "FAIL"), [("ok   " if x else "FAIL ") + t for t, x in checks]


def _median(xs: list[float]) -> float:
    xs = sorted(xs)
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def write_report(pairs: list[Pair], stats: dict) -> str:
    result, lines = verdict(pairs)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["clip", "kind", "who", "before_t", "after_t", "p_same"])
        for p in pairs:
            w.writerow([p.clip, p.kind, p.who, f"{p.before[0].t:.2f}", f"{p.after[0].t:.2f}",
                        "" if p.p_same is None else f"{p.p_same:.3f}"])
    c = PASS_RULE["cutoff"]
    md = ["# Part 2, Step 2: easy-case gate",
          "",
          "Can Jev tell the same person from a different one on the three easy clips? Each pair is two cut-outs "
          "side by side (left: before, right: after), and Jev is asked: "
          f"\"{config()['jev']['prompts']['crop']}\"",
          "",
          f"- **same:** the last {N_VIEWS} views before the person disappeared against the first {N_VIEWS} after "
          f"they came back ({SPACING_S} s apart)",
          f"- **different:** the other person at the same \"before\" moments against the same \"after\" views",
          f"- Views whose cut-out also holds more than {MAX_OTHER_IN:.0%} of someone else are skipped, so each "
          "picture shows one person, as the prompt says (in e2 the two walk side by side from 2.5 to 4.6 s).",
          "- Pairs from one reappearance are correlated: this is 3 events, not "
          f"{len(pairs)} independent tests.",
          "",
          f"## Result: **{result}**",
          "",
          "Pass rule (fixed in the plan before any result was seen):",
          ""] + [f"- {t}" for t in lines] + ["", "## Per clip", "",
          "| Clip | Kind | Pairs | Right at 0.5 | Median P(same) | Lowest | Highest |", "|---|---|---|---|---|---|---|"]
    for cid in sorted({p.clip for p in pairs}):
        for kind in ("same", "different"):
            ps = [p for p in pairs if p.clip == cid and p.kind == kind and p.p_same is not None]
            if not ps:
                continue
            v = [p.p_same for p in ps]
            md.append(f"| {cid} | {kind} | {len(ps)} | {sum(p.right(c) for p in ps)}/{len(ps)} | "
                      f"{_median(v):.2f} | {min(v):.2f} | {max(v):.2f} |")
    wrong = [p for p in pairs if p.right(c) is False]
    shutil.rmtree(FAILURES, ignore_errors=True)
    md += ["", f"## Wrong at {c} ({len(wrong)})", ""]
    if wrong:
        FAILURES.mkdir(parents=True, exist_ok=True)
        md += ["| Clip | Kind | Who | Before (s) | After (s) | P(same) | Picture |", "|---|---|---|---|---|---|---|"]
        for p in sorted(wrong, key=lambda p: (p.clip, p.kind, p.before[0].t, p.after[0].t)):
            name = f"{p.clip}__{p.kind}__{p.before[0].i}-{p.after[0].i}.jpg"
            shutil.copy(p.image, FAILURES / name)
            md.append(f"| {p.clip} | {p.kind} | {p.who} | {p.before[0].t:.2f} | {p.after[0].t:.2f} | "
                      f"{p.p_same:.2f} | [picture](failures/part2_gate/{name}) |")
    else:
        md.append("None.")
    md += ["", f"Jev calls this run: {stats['new_calls']} new ({stats['failed']} failed), "
               f"cost ${stats['cost']:.4f}. Every answer is cached; re-running rebuilds this report with no calls.",
           f"All answers: `reports/{RESULTS.name}`."]
    REPORT.write_text("\n".join(md) + "\n")
    return result
