"""Tests for --crop person. No API calls and no real detector: both are fakes."""

from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from video_ask import ask, crop

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


# ---- crop geometry ----

def test_crop_is_padded_and_4_by_3():
    x0, y0, x1, y1 = crop.crop_box([600, 200, 680, 500, 0.9], 1280, 720)  # standing person, 80 x 300
    assert abs((x1 - x0) / (y1 - y0) - 4 / 3) < 0.01
    assert y1 - y0 == round(300 * 1.4) and x0 < 600 and x1 > 680  # 20% padding top and bottom


def test_lying_person_keeps_full_width():
    x0, y0, x1, y1 = crop.crop_box([400, 600, 800, 680, 0.9], 1280, 720)  # 400 x 80, on the floor
    assert x1 - x0 == round(400 * 1.4) and abs((x1 - x0) / (y1 - y0) - 4 / 3) < 0.01


def test_crop_shifts_inside_the_frame_and_has_a_minimum_size():
    x0, y0, x1, y1 = crop.crop_box([0, 0, 10, 20, 0.9], 1280, 720)  # tiny person in the corner
    assert (x0, y0) == (0, 0) and x1 - x0 == crop.MIN_CROP_W
    x0, y0, x1, y1 = crop.crop_box([1270, 700, 1280, 720, 0.9], 1280, 720)
    assert (x1, y1) == (1280, 720)


def test_crop_taller_than_the_frame_is_centred_not_shrunk():
    x0, y0, x1, y1 = crop.crop_box([500, 0, 700, 720, 0.9], 1280, 720)
    assert y1 - y0 > 720 and y0 < 0  # the black margin is filled in by PIL, the person isn't cut


# ---- end to end, fake detector and fake model ----

def make_video(path: Path, seconds: float = 2.0) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10",
                    "-t", str(seconds), "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@needs_ffmpeg
def test_end_to_end_person_crop(tmp_path, monkeypatch):
    # Frames 0.0 and 0.5: nobody; 1.0: two people; 1.5: one person.
    boxes = {0: [], 1: [], 2: [[10, 10, 60, 160, 0.5], [300, 100, 360, 300, 0.9]], 3: [[300, 100, 360, 300, 0.8]]}
    seen = []

    def fake_detect(path):
        seen.append(path)
        return boxes[len(seen) - 1]

    monkeypatch.setattr(crop, "_detect", fake_detect)
    calls = []

    def fake_call(image, prompt, model_id):
        calls.append(Path(image).name)
        person = int(re.search(r"person(\d)", Path(image).name).group(1))
        return {"p_yes": 0.9 if person == 2 else 0.2, "latency_s": 0.01, "in_tokens": 850}

    v = make_video(tmp_path / "v.mp4")
    out, cache = tmp_path / "out", tmp_path / "c.jsonl"
    r = ask.run(v, "Q?", out, crop="person", call=fake_call, cache_path=cache, quiet=True)
    # Most confident box first, so at 1.0 s person1 is the 0.9 box.
    assert calls == ["t0001.00_person1.jpg", "t0001.00_person2.jpg", "t0001.50_person1.jpg"]
    assert r["model_calls_all_looks"] == 3 and r["settings"]["crop"] == "person"
    rows = list(csv.DictReader(open(out / "timeline.csv")))
    assert [x["people"] for x in rows] == ["0", "0", "2", "1"]
    assert [x["p_yes"] for x in rows] == ["0.0", "0.0", "0.9", "0.2"]  # highest of the people
    assert rows[0]["error"] == "no person found" and rows[2]["image"] == "looks/t0001.00_person2.jpg"
    with Image.open(out / rows[2]["image"]) as im:
        assert im.size == (512, 384)
    with Image.open(out / "frames" / "t0001.00.jpg") as im:
        assert im.size == (640, 360)  # crops are cut from the full-size frame
    assert json.loads((out / "people.json").read_text())["1"][0][4] == 0.9
    assert r["answer"] == "yes" and [(e["start_s"], e["end_s"]) for e in r["events"]] == [(1.0, 1.0)]
    # Re-run: boxes and answers come from the caches, nothing is detected or asked again.
    seen.clear(), calls.clear()
    monkeypatch.setattr(crop, "_detect", lambda p: pytest.fail("detector called again"))
    r2 = ask.run(v, "Q?", out, crop="person", call=fake_call, cache_path=cache, quiet=True)
    assert calls == [] and r2["events"] == r["events"]


@needs_ffmpeg
def test_crop_needs_one_frame(tmp_path):
    v = make_video(tmp_path / "v.mp4")
    with pytest.raises(SystemExit, match="frames 1 only"):
        ask.run(v, "Q?", tmp_path / "o", crop="person", frames=2, cache_path=tmp_path / "c.jsonl", quiet=True)


def test_experiment_f_is_person_questions_only():
    from video_ask.experiments import settings

    (exp, sid, s), = settings(["F"])
    assert (exp, sid, s["crop"], s["questions"]) == ("F", "crop_person", "person", ["fall", "vest"])
