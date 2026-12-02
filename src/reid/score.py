"""Score a method's identities against the labels.

Every labelled segment that doesn't start in the clip's first frame, and isn't `unclear`, is one decision:
  reappearance   its person was seen in an earlier segment
  newcomer       its person wasn't seen before
The method's answer is whatever earlier segment shares its identity (the most recent one, if several):
  correct      reappearance joined to the right person
  mixup        reappearance joined to a different person (the costly mistake)
  missed       reappearance treated as a new person
  new_ok       newcomer kept as a new person
  new_mixup    newcomer joined to someone else (also a mix-up: that person now "continues" as the wrong one)
"""

from __future__ import annotations

from dataclasses import dataclass

from .data import EDGE_S, Segment

OUTCOMES = ("correct", "mixup", "missed", "new_ok", "new_mixup")


@dataclass
class Scored:
    seg: Segment
    truth: str             # reappearance | newcomer
    gap_s: float | None    # reappearances: time since this person was last seen
    outcome: str
    joined_to: str | None  # the person the method joined it to, if any


def seg_identity_from_tracks(segs: list[Segment], ident: dict[int, str]) -> dict[str, str]:
    """For methods that label whole ByteTrack pieces: every segment of a piece shares the piece's identity."""
    return {s.sid: ident.get(s.tid, f"t{s.tid}") for s in segs}


def score(segs: list[Segment], seg_ident: dict[str, str], first_t: float = 0.0) -> list[Scored]:
    segs = sorted(segs, key=lambda s: (s.start, s.tid))
    out = []
    for s in segs:
        if s.person == "unclear" or s.start <= first_t + EDGE_S:
            continue
        earlier = [e for e in segs if e.start < s.start and e.person != "unclear"]
        same_person = [e for e in earlier if e.person == s.person]
        truth = "reappearance" if same_person else "newcomer"
        gap = s.start - max(e.end for e in same_person) if same_person else None
        linked = [e for e in earlier if seg_ident.get(e.sid) == seg_ident.get(s.sid)]
        joined = max(linked, key=lambda e: e.start).person if linked else None
        if truth == "reappearance":
            outcome = "missed" if joined is None else "correct" if joined == s.person else "mixup"
        else:
            outcome = "new_ok" if joined is None else "new_mixup"
        out.append(Scored(s, truth, None if gap is None else round(gap, 3), outcome, joined))
    return out


def gap_bin(g: float | None) -> str:
    if g is None:
        return "–"
    return "under 1 s" if g < 1 else "1–3 s" if g <= 3 else "over 3 s"
