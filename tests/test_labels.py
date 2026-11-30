"""check-labels catches bad label files. Uses a tiny synthetic clip; no API calls."""

from __future__ import annotations

import shutil

import pytest

from video_ask.labels import check
from test_tool import make_video

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
HEADER = "question_id,kind,start_s,end_s,checked,notes\n"


def setup(tmp_path, labels: str | None, lookalike="no", questions="vest"):
    (tmp_path / "clips.csv").write_text("clip_id,questions,source,lookalike,people,scene,notes\n"
                                        f"c1,{questions},flow_week5,{lookalike},1,s,\n")
    (tmp_path / "c1").mkdir()
    make_video(tmp_path / "c1" / "clip.mp4", seconds=3.0)
    if labels is not None:
        (tmp_path / "c1" / "labels.csv").write_text(HEADER + labels)
    return tmp_path


def test_good_labels_pass(tmp_path):
    ok, lines = check(setup(tmp_path, "vest,unclear,1.0,1.5,drafter,taking it off\nvest,yes,1.5,3.0,user,\n"))
    assert ok, lines


def test_header_only_is_no_throughout(tmp_path):
    assert check(setup(tmp_path, "", lookalike="yes"))[0]


@pytest.mark.parametrize("row,msg", [
    ("vest,yes,1.0,9.0,user,\n", "times"),
    ("vest,yes,2.0,1.0,user,\n", "times"),
    ("vest,maybe,1.0,2.0,user,\n", "kind"),
    ("vest,yes,1.0,2.0,y,\n", "checked"),
    ("run,yes,1.0,2.0,user,\n", "isn't asked"),
    ("vest,unclear,1.0,2.0,user,\n", "needs a note"),
    ("vest,yes,0.5,2.0,user,\nvest,yes,1.5,2.5,user,\n", "overlap"),
])
def test_bad_rows_fail(tmp_path, row, msg):
    ok, lines = check(setup(tmp_path, row))
    assert not ok and any(msg in ln for ln in lines), lines


def test_lookalike_with_yes_row_fails(tmp_path):
    ok, lines = check(setup(tmp_path, "vest,yes,1.0,2.0,user,\n", lookalike="yes"))
    assert not ok and any("look-alike" in ln for ln in lines)


def test_missing_labels_waits(tmp_path):
    ok, lines = check(setup(tmp_path, None))
    assert not ok and lines == ["WAIT c1: no labels yet"]


def test_unknown_question_fails(tmp_path):
    ok, lines = check(setup(tmp_path, "", questions="smoke"))
    assert not ok and any("unknown question" in ln for ln in lines)
