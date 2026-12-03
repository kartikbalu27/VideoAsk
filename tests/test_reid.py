"""Part 2 tests. No API calls and no detector: tracks are hand-made and Jev is a fake."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from reid import data as rdata
from reid import methods, score
from reid.data import Box, Frame, Piece, Segment, pieces
from reid.pictures import JevJudge, build, read_frames

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
W4 = {"det_min_conf": 0.3, "dup_overlap": 0.7, "stitch_gap_s": 2.0, "stitch_dist_h": 0.75, "ref_window_s": 3.0}


def frames_from(spec: dict[int, list[tuple[float, float]]], fps: float = 10, n: int = 100) -> list[Frame]:
    """spec: track id -> [(start_s, end_s)] while visible; a 50x200 box at x = 100 * id (+ 10 per later stretch)."""
    out = []
    for i in range(n):
        t = round(i / fps, 4)
        boxes = []
        for tid, spans in spec.items():
            for k, (a, b) in enumerate(spans):
                if a <= t <= b:
                    x = 100 * tid + 10 * k
                    boxes.append(Box(x, 100, x + 50, 300, 0.9, tid))
        out.append(Frame(i, t, boxes))
    return out


def seg(tid, a, b, person, event="behind"):
    return Segment(tid, a, b, person, event, "drafter", "")


# ---- pieces and labels ----

def test_pieces_are_in_start_order():
    ps = pieces(frames_from({2: [(0.0, 1.0)], 1: [(0.5, 2.0)]}))
    assert list(ps) == [2, 1] and ps[1].start == 0.5 and ps[1].end == 2.0


def _write_clip(tmp: Path, rows: list[str], spec) -> Path:
    d = tmp / "c1"
    d.mkdir(parents=True)
    (d / "clip.mp4").write_bytes(b"")
    with open(d / "tracks_bytetrack.jsonl", "w") as f:
        for fr in frames_from(spec):
            f.write(json.dumps({"i": fr.i, "t": fr.t, "boxes": [[b.x0, b.y0, b.x1, b.y1, b.conf, b.tid]
                                                                for b in fr.boxes]}) + "\n")
    (d / "people.csv").write_text(",".join(rdata.LABEL_COLUMNS) + "\n" + "\n".join(rows) + "\n")
    (tmp / "clips.csv").write_text("clip_id,kind,people,events,notes\nc1,easy,2,,\n")
    return tmp


def test_check_labels_pass_and_fail(tmp_path):
    spec = {1: [(0.0, 3.0)], 2: [(4.0, 6.0)]}
    ok_dir = _write_clip(tmp_path / "ok", ["1,0,3,A,start,drafter,", "2,4,6,A,behind,user,"], spec)
    assert rdata.check(ok_dir)[0]
    bad = _write_clip(tmp_path / "bad", ["1,0,2,A,start,drafter,", "2,4,6,a,walks,maybe,"], spec)
    ok, lines = rdata.check(bad)
    text = "\n".join(lines)
    assert not ok and "piece 1: rows cover" in text and "capital letter" in text and "event must be" in text
    assert "checked must be" in text


def test_check_labels_split_piece(tmp_path):
    spec = {1: [(0.0, 6.0)]}
    good = _write_clip(tmp_path / "g", ["1,0,3,A,start,drafter,", "1,3,6,B,swap,user,"], spec)
    assert rdata.check(good)[0]
    same = _write_clip(tmp_path / "s", ["1,0,3,A,start,drafter,", "1,3,6,A,swap,user,"], spec)
    assert "split only where the person changes" in "\n".join(rdata.check(same)[1])


# ---- scoring ----

def test_score_outcomes():
    segs = [seg(1, 0, 2, "A", "start"), seg(2, 0, 2, "B", "start"),
            seg(3, 3, 5, "A"), seg(4, 3.5, 5, "B"), seg(5, 6, 8, "C", "enters"), seg(6, 6, 8, "unclear")]
    ident = {"1@0": "x", "2@0": "y", "3@3": "x", "4@3.5": "x", "5@6": "y", "6@6": "z"}
    got = {s.seg.tid: (s.truth, s.outcome, s.joined_to) for s in score.score(segs, ident)}
    assert got == {3: ("reappearance", "correct", "A"),
                   4: ("reappearance", "mixup", "A"),       # most recent earlier segment of x is A (tid 3)
                   5: ("newcomer", "new_mixup", "B")}        # first-frame and unclear segments aren't scored
    floor = score.seg_identity_from_tracks(segs, methods.floor({s.tid: None for s in segs}))
    assert [s.outcome for s in score.score(segs, floor)] == ["missed", "missed", "new_ok"]


def test_gap_and_bins():
    s = score.score([seg(1, 0, 2, "A", "start"), seg(2, 6.5, 8, "A")], {"1@0": "a", "2@6.5": "b"})
    assert s[0].gap_s == 4.5 and score.gap_bin(4.5) == "over 3 s" and score.gap_bin(0.4) == "under 1 s"


def test_swap_inside_a_piece_is_a_mixup_for_bytetrack_methods():
    segs = [seg(1, 0, 3, "A", "start"), seg(2, 0, 9, "B", "start"), seg(1, 3, 6, "B", "swap")]
    s = score.score(segs, score.seg_identity_from_tracks(segs, methods.floor({1: 0, 2: 0})))
    assert [(x.outcome, x.joined_to) for x in s] == [("mixup", "A")]


# ---- Week 4 stitching ----

def test_week4_joins_near_and_soon_only():
    fr = frames_from({1: [(0.0, 2.0)], 2: [(3.0, 4.0)], 3: [(7.0, 8.0)]})
    # piece 2 starts 1 s after piece 1, 100 px away, standing height 200 -> within 0.75 heights
    # piece 3 starts 3 s after piece 2: beyond the 2 s limit as delivered
    ident = methods.week4(fr, W4)
    assert ident[1] == ident[2] != ident[3]
    assert len({methods.week4(fr, W4, gap_s=math.inf)[t] for t in (1, 2, 3)}) == 1


def test_week4_does_not_join_far_away():
    fr = frames_from({1: [(0.0, 2.0)], 5: [(2.5, 4.0)]})  # 400 px away = 2 standing heights
    ident = methods.week4(fr, W4)
    assert ident[1] != ident[5]


# ---- BoT-SORT matching ----

def test_botsort_segments_take_the_most_overlapping_id():
    bt = frames_from({1: [(0.0, 2.0)], 2: [(3.0, 5.0)]})
    other = [Frame(f.i, f.t, [Box(b.x0 + 2, b.y0, b.x1 + 2, b.y1, b.conf, 7) for b in f.boxes]) for f in bt]
    segs = [seg(1, 0, 2, "A", "start"), seg(2, 3, 5, "A")]
    got = methods.botsort_segments(segs, bt, other)
    assert got == {"1@0": "b7", "2@3": "b7"}
    empty = methods.botsort_segments(segs, bt, [Frame(f.i, f.t, []) for f in bt])
    assert empty["1@0"] != empty["2@3"]


# ---- Jev linker ----

def test_jev_links_best_lost_candidate_above_cutoff():
    ps = pieces(frames_from({1: [(0.0, 2.0)], 2: [(0.0, 9.0)], 3: [(3.0, 5.0)], 4: [(6.0, 8.0)]}))
    asked = []

    def compare(before, after):
        asked.append(([p.tid for p in before], after.tid))
        return {(1, 3): 0.9, (1, 4): 0.3}.get((before[0].tid, after.tid), 0.1)

    ident, decisions = methods.jev(ps, compare, cutoff=0.7)
    assert ident[3] == ident[1] and ident[4] not in (ident[1], ident[2])
    # piece 2 is on screen the whole time, so it's never a candidate; once 3 joins 1, they're one candidate
    assert asked == [([1], 3), ([1, 3], 4)]
    assert [d.chosen for d in decisions] == [ident[1], None]


def test_jev_failed_call_cant_be_chosen_and_shortlist_filters():
    ps = pieces(frames_from({1: [(0.0, 2.0)], 3: [(3.0, 5.0)]}))
    ident, _ = methods.jev(ps, lambda b, a: None, cutoff=0.5)
    assert ident[3] != ident[1]
    ident, dec = methods.jev(ps, lambda b, a: 0.99, cutoff=0.5, shortlist=lambda m, p: False)
    assert ident[3] != ident[1] and dec == []


# ---- pictures and the Jev judge ----

def _frames(n=3):
    return {i: Image.new("RGB", (1280, 720), (40 * i, 80, 120)) for i in range(n)}


def test_views_have_the_right_layout():
    a = Piece(1, [(Frame(0, 0.0, []), Box(100, 100, 200, 400, 0.9, 1)), (Frame(1, 0.1, []), Box(110, 100, 210, 400, 0.9, 1))])
    b = Piece(2, [(Frame(2, 3.0, []), Box(600, 100, 700, 400, 0.9, 2))])
    fr = _frames()
    assert build("crop", [a], b, fr).size == (1024, 384)
    assert build("multi", [a], b, fr).size == (1024, 768)
    whole = build("whole", [a], b, fr)
    assert whole.size == (1024, 384) and whole.getpixel((round(110 * 0.4), 200))[0] > 200  # red box edge


def make_video(path: Path) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10", "-t", "1",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@needs_ffmpeg
def test_read_frames_and_judge_cache(tmp_path):
    v = make_video(tmp_path / "v.mp4")
    got = read_frames(v, {0, 7})
    assert sorted(got) == [0, 7] and got[7].size == (320, 240)
    a = Piece(1, [(Frame(0, 0.0, []), Box(10, 10, 60, 200, 0.9, 1))])
    b = Piece(2, [(Frame(7, 0.7, []), Box(200, 10, 250, 200, 0.9, 2))])
    calls = []

    def fake(image, prompt, model_id):
        calls.append(image)
        return {"p_yes": 0.8, "in_tokens": 1700}

    kw = dict(video=v, view="crop", prompt="same?", model_id="jev-x", price=0.042, out_dir=tmp_path / "pairs",
              cache_path=tmp_path / "c.jsonl")
    dry = JevJudge(**kw, dry_run=True)
    assert dry([a], b) is None and dry.new_calls == 1  # counted, not called
    j = JevJudge(**kw, call=fake)
    assert j([a], b) == 0.8 and len(calls) == 1 and j.cost > 0
    j2 = JevJudge(**kw, call=fake)
    assert j2([a], b) == 0.8 and len(calls) == 1 and j2.new_calls == 0  # from the cache


# ---- the easy-case gate ----

def test_gate_pairs_and_verdict(tmp_path):
    from reid import gate

    # A: piece 1 until 2 s, back as piece 3 from 4 s; B (piece 9, far to the right) in view throughout
    d = _write_clip(tmp_path, ["1,0,2,A,start,drafter,", "9,0,9.9,B,start,drafter,", "3,4,9.9,A,behind,drafter,"],
                    {1: [(0.0, 2.0)], 9: [(0.0, 9.9)], 3: [(4.0, 9.9)]})
    (d / "clips.csv").write_text("clip_id,kind,people,events,notes\nc1,easy,2,,\n")
    pairs = gate.all_pairs(d)
    same = [p for p in pairs if p.kind == "same"]
    diff = [p for p in pairs if p.kind == "different"]
    assert len(same) == len(diff) == 25
    assert sorted({p.before[0].t for p in same}) == [0.8, 1.1, 1.4, 1.7, 2.0]  # 10 fps, at least 0.25 s apart
    assert sorted({p.after[0].t for p in same}) == [4.0, 4.3, 4.6, 4.9, 5.2]
    assert {p.before[1].tid for p in diff} == {9} and {p.after[1].tid for p in diff} == {3}
    assert all(p.before[0].i == q.before[0].i for p, q in zip(same, diff))  # same moments
    assert gate.verdict(pairs)[0] == "INCOMPLETE"
    for p in pairs:
        p.p_same = 0.9 if p.kind == "same" else 0.1
    assert gate.verdict(pairs)[0] == "PASS"
    for p in diff[:3]:
        p.p_same = 0.75  # 3 different pairs at 0.7 or above: one too many, though 88% right overall fails too
    result, lines = gate.verdict(pairs)
    assert result == "FAIL" and any(l.startswith("FAIL different pairs at 0.7") for l in lines)


def test_gate_views_are_spaced():
    from reid.gate import _views

    seen = [(Frame(i, i / 24, []), Box(0, 0, 1, 1, 0.9, 1)) for i in range(48)]
    back = _views(seen, True)
    assert [f.i for f, _ in back] == [23, 29, 35, 41, 47]
    assert [f.i for f, _ in _views(seen, False)] == [0, 6, 12, 18, 24]


def test_gate_skips_views_with_someone_else_in_the_cutout():
    from reid.gate import _seen, crowded

    # person 1 at x 100-200; person 2 right next to them; a low-confidence box (not counted) further on
    f = Frame(0, 0.0, [Box(100, 100, 200, 400, 0.9, 1), Box(210, 100, 310, 400, 0.9, 2),
                       Box(800, 100, 900, 400, 0.3, 9)])
    g = Frame(1, 0.1, [Box(100, 100, 200, 400, 0.9, 1), Box(900, 100, 1000, 400, 0.9, 2)])
    assert crowded(f, f.boxes[0], (1280, 720)) > 0.25 and crowded(g, g.boxes[0], (1280, 720)) == 0.0
    seg_ = seg(1, 0, 1, "A")
    assert [fr.i for fr, _ in _seen([f, g], seg_, (1280, 720))] == [1] and len(_seen([f, g], seg_)) == 2
