"""Scoring rules for video-ask evaluate, on hand-made results (no video, no API)."""

from video_ask.evaluate import score
from video_ask.labels import Interval


def result(events, timeline, cutoff=0.7):
    return {"events": [{"start_s": a, "end_s": b} for a, b in events], "_timeline": timeline,
            "settings": {"cutoff": cutoff}, "looks": len(timeline), "cost_usd_all_looks": 0.0, "_seconds": 0.0}


FALL = [Interval("fall", "unclear", 2.0, 3.0, "user", "falling"), Interval("fall", "yes", 3.0, 10.0, "user", "")]


def test_caught_with_early_start_and_no_false_event():
    c = score("base", "c", "fall", result([(2.5, 9.5)], [(2.5, 0.9), (3.0, 0.9), (9.5, 0.9)]), FALL)
    assert c.right and c.caught == 1 and c.false_events == 0 and c.start_errors == [-0.5]


def test_event_only_inside_unclear_is_ignored():
    c = score("base", "c", "fall", result([(2.0, 2.5)], [(2.0, 0.9), (2.5, 0.9), (3.5, 0.1)]), FALL)
    assert not c.answer and c.caught == 0 and c.false_events == 0 and not c.right


def test_false_event_on_a_no_clip():
    c = score("base", "c", "fall", result([(4.0, 4.5)], [(4.0, 0.8), (4.5, 0.75), (5.0, 0.1)]), [])
    assert c.answer and not c.right and c.false_events == 1 and c.evidence_scored == 2 and c.evidence_in == 0


def test_look_accuracy_skips_unclear_looks_and_counts_failed_as_unscored():
    c = score("base", "c", "fall", result([(3.0, 3.0)], [(2.5, 0.9), (3.0, 0.9), (3.5, None), (4.0, 0.2)]), FALL)
    assert (c.looks_right, c.looks_scored) == (1, 2)
