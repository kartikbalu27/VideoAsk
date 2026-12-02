"""The re-joining methods. Each one says, for every ByteTrack piece (or labelled segment), which identity it
belongs to. Methods never see the labels; only the scoring does.

  floor     plain ByteTrack: every piece is its own person
  week4     Week 4's stitching (week4/src/fall_events/tracks.py, copied and adapted): a new piece is the same
            person as a lost one if it starts within stitch_gap_s and within stitch_dist_h standing heights
  botsort   BoT-SORT + re-ID, run as its own tracker; each labelled segment takes the BoT-SORT ID that overlaps
            it most (IoU >= 0.5)
  jev       when a piece starts, every identity not on screen is a candidate; Jev scores P(same) for each and
            the piece joins the best one if P(same) >= cutoff, otherwise it's a new person
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

from .data import Box, Frame, Piece, Segment

IOU_MATCH = 0.5


def floor(ps: dict[int, Piece]) -> dict[int, str]:
    return {tid: f"t{tid}" for tid in ps}


# ---------- Week 4 stitching ----------

def _overlap_of_smaller(a: Box, b: Box) -> float:
    iw = max(0.0, min(a.x1, b.x1) - max(a.x0, b.x0))
    ih = max(0.0, min(a.y1, b.y1) - max(a.y0, b.y0))
    smaller = min((a.x1 - a.x0) * a.h, (b.x1 - b.x0) * b.h)
    return iw * ih / smaller if smaller > 0 else 0.0


@dataclass
class _Logical:
    lid: int
    last_t: float = 0.0
    last_centre: tuple[float, float] = (0.0, 0.0)
    heights: list = field(default_factory=list)  # (t, box height) over the last ref_window_s

    def ref_h(self) -> float:
        return max((h for _, h in self.heights), default=0.0)


def week4(frames: list[Frame], cfg: dict, gap_s: float | None = None) -> dict[int, str]:
    """Replay Week 4's causal cleaning + stitching over the ByteTrack boxes. Returns {raw track id: identity}.
    gap_s overrides stitch_gap_s (None = as delivered)."""
    det_min, dup, dist, window = cfg["det_min_conf"], cfg["dup_overlap"], cfg["stitch_dist_h"], cfg["ref_window_s"]
    gap = cfg["stitch_gap_s"] if gap_s is None else gap_s
    logical: dict[int, _Logical] = {}
    raw_to_lid: dict[int, int] = {}
    nxt = 1
    for fr in frames:
        ps = [b for b in fr.boxes if b.conf >= det_min and b.tid is not None]
        ps.sort(key=lambda b: (b.tid in raw_to_lid, b.conf), reverse=True)
        kept: list[Box] = []
        for b in ps:
            if all(_overlap_of_smaller(b, k) <= dup for k in kept):
                kept.append(b)
        out: dict[int, Box] = {}
        new = []
        for b in kept:
            if b.tid in raw_to_lid and raw_to_lid[b.tid] not in out:
                out[raw_to_lid[b.tid]] = b
            else:
                new.append(b)
        for b in new:
            cx, cy = b.centre
            best, best_d = None, None
            for lg in logical.values():
                if lg.lid in out or fr.t - lg.last_t > gap:
                    continue
                ref = max(lg.ref_h(), b.h)
                d = ((cx - lg.last_centre[0]) ** 2 + (cy - lg.last_centre[1]) ** 2) ** 0.5
                if d <= dist * ref and (best_d is None or d < best_d):
                    best, best_d = lg, d
            if best is None:
                best = _Logical(nxt)
                logical[nxt] = best
                nxt += 1
            raw_to_lid.setdefault(b.tid, best.lid)
            out[best.lid] = b
        for lid, b in out.items():
            lg = logical[lid]
            lg.last_t, lg.last_centre = fr.t, b.centre
            lg.heights = [(t, h) for t, h in lg.heights if fr.t - t <= window] + [(fr.t, b.h)]
    all_tids = {b.tid for fr in frames for b in fr.boxes if b.tid is not None}
    # Pieces Week 4 never used (all boxes below det_min_conf, or always a duplicate) stay on their own.
    return {tid: f"w{raw_to_lid[tid]}" if tid in raw_to_lid else f"t{tid}" for tid in all_tids}


# ---------- BoT-SORT ----------

def botsort_segments(segs: list[Segment], bt_frames: list[Frame], other: list[Frame]) -> dict[str, str]:
    """{segment id: identity} from another tracker's IDs: for each segment, the other tracker's ID whose box
    overlaps the segment's ByteTrack box (IoU >= 0.5) in the most frames. No overlap at all = its own identity."""
    by_i = {f.i: f for f in other}
    out = {}
    for s in segs:
        votes: Counter = Counter()
        for fr in bt_frames:
            if not s.start - 1e-6 <= fr.t <= s.end + 1e-6:
                continue
            mine = [b for b in fr.boxes if b.tid == s.tid]
            if not mine or fr.i not in by_i:
                continue
            cands = [(mine[0].iou(o), o.tid) for o in by_i[fr.i].boxes if o.tid is not None]
            best = max(cands, default=(0.0, None))
            if best[0] >= IOU_MATCH:
                votes[best[1]] += 1
        out[s.sid] = f"b{votes.most_common(1)[0][0]}" if votes else f"none:{s.sid}"
    return out


# ---------- Jev ----------

Compare = Callable[[list[Piece], Piece], float | None]


@dataclass
class Decision:
    tid: int
    start: float
    scores: dict[str, float | None]  # candidate identity -> P(same)
    chosen: str | None               # identity joined, or None = new person


def jev(ps: dict[int, Piece], compare: Compare, cutoff: float,
        shortlist: Callable[[list[Piece], Piece], bool] | None = None) -> tuple[dict[int, str], list[Decision]]:
    """Link pieces in start order. compare(candidate's pieces, new piece) -> P(same), or None if the call failed
    (then that candidate can't be chosen). shortlist, if given, drops candidates before Jev is asked."""
    ident: dict[int, str] = {}
    members: dict[str, list[Piece]] = {}
    decisions = []
    for tid, p in ps.items():  # ps is in start order
        lost = {i: m for i, m in members.items() if max(q.end for q in m) < p.start}
        if shortlist:
            lost = {i: m for i, m in lost.items() if shortlist(m, p)}
        scores = {i: compare(m, p) for i, m in lost.items()}
        valid = {i: s for i, s in scores.items() if s is not None}
        best = max(valid, key=valid.get, default=None)
        chosen = best if best is not None and valid[best] >= cutoff else None
        if lost:
            decisions.append(Decision(tid, p.start, scores, chosen))
        ident[tid] = chosen or f"j{tid}"
        members.setdefault(ident[tid], []).append(p)
    return ident, decisions
