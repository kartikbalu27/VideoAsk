"""Unit tests for Step 1. No API calls: the model is a fake that reads the look time from the image name."""

from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from video_ask import ask, looks
from video_ask.config import build_prompt, model_settings
from video_ask.events import build_events
from video_ask.evidence import evidence_name
from video_ask.models.gemma import parse

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def make_video(path: Path, seconds: float = 2.0, fps: int = 10) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate={fps}",
                    "-t", str(seconds), "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


# ---- frame timing ----

def test_frame_index_matches_week4_rule():
    assert [looks.frame_index(looks.look_time(k, 0.5), 24) for k in range(4)] == [0, 12, 24, 36]
    assert looks.look_time(3, 0.1) == 0.3  # no float drift


@needs_ffmpeg
@pytest.mark.parametrize("every,expected", [
    (0.5, [0.0, 0.5, 1.0, 1.5]),
    (1.0, [0.0, 1.0]),
    (0.25, [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75]),
])
def test_extract_frames_times(tmp_path, every, expected):
    v = make_video(tmp_path / "v.mp4")  # 20 frames at 10 fps
    got = looks.extract_frames(v, tmp_path / "f", every)
    assert [t for t, _ in got] == expected
    assert all(p.exists() for _, p in got)
    with Image.open(got[0][1]) as im:
        assert im.size == (512, 384)


@needs_ffmpeg
def test_coarser_looks_are_a_subset_of_finer_ones(tmp_path):
    """Looks every 0.5 s are the same frames as every other 0.25 s look, so experiment B reuses the cache."""
    v = make_video(tmp_path / "v.mp4")
    fine = dict(looks.extract_frames(v, tmp_path / "a", 0.25))
    coarse = dict(looks.extract_frames(v, tmp_path / "b", 0.5))
    for t, p in coarse.items():
        assert p.read_bytes() == fine[t].read_bytes()


# ---- tiling ----

COLOURS = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)]


def _solid(tmp_path, n):
    paths = []
    for i in range(n):
        p = tmp_path / f"c{i}.png"
        Image.new("RGB", (512, 384), COLOURS[i]).save(p)
        paths.append(p)
    return paths


def _near(a, b):
    return all(abs(x - y) < 20 for x, y in zip(a, b))


def test_tile_two_side_by_side(tmp_path):
    im = looks.tile(_solid(tmp_path, 2))
    assert im.size == (1024, 384)
    assert _near(im.getpixel((256, 192)), COLOURS[0]) and _near(im.getpixel((768, 192)), COLOURS[1])


def test_tile_four_in_reading_order(tmp_path):
    im = looks.tile(_solid(tmp_path, 4))
    assert im.size == (1024, 768)
    centres = [(256, 192), (768, 192), (256, 576), (768, 576)]  # oldest top-left, then right, then down
    assert all(_near(im.getpixel(c), col) for c, col in zip(centres, COLOURS))


def test_build_looks_uses_previous_looks_and_pads_at_start(tmp_path):
    frames = [(t, p) for t, p in zip([0.0, 0.5, 1.0, 1.5], _solid(tmp_path, 4))]
    got = looks.build_looks(frames, 4, tmp_path / "looks")
    assert [ft for _, _, ft in got] == [[0.0] * 4, [0.0, 0.0, 0.0, 0.5], [0.0, 0.0, 0.5, 1.0], [0.0, 0.5, 1.0, 1.5]]
    assert [ft for _, _, ft in looks.build_looks(frames, 2, tmp_path / "l2")][2] == [0.5, 1.0]
    assert [p for _, p, _ in looks.build_looks(frames, 1, tmp_path / "l1")] == [p for _, p in frames]


# ---- events ----

def L(*ps):
    return [(i * 0.5, p) for i, p in enumerate(ps)]


def test_event_run_and_stats():
    ev = build_events(L(0.1, 0.8, 0.9, 0.75, 0.2), 0.7)
    assert len(ev) == 1
    e = ev[0]
    assert (e.start_s, e.end_s, e.peak_s, e.yes_looks) == (0.5, 1.5, 1.0, 3)
    assert e.peak_p_yes == 0.9 and abs(e.mean_p_yes - (0.8 + 0.9 + 0.75) / 3) < 1e-9


def test_one_no_look_inside_a_run_is_allowed():
    assert len(build_events(L(0.8, 0.3, 0.8), 0.7)) == 1


def test_two_no_looks_split_the_run():
    ev = build_events(L(0.8, 0.3, 0.3, 0.8), 0.7)
    assert [(e.start_s, e.end_s) for e in ev] == [(0.0, 0.0), (1.5, 1.5)]


def test_cutoff_is_inclusive_and_failed_looks_are_not_yes():
    assert len(build_events(L(0.7), 0.7)) == 1
    assert build_events(L(0.69, None), 0.7) == []
    assert len(build_events(L(0.9, None, 0.9), 0.7)) == 1  # a failed call counts as a gap, not a split


def test_max_gap_zero():
    assert len(build_events(L(0.8, 0.3, 0.8), 0.7, max_gap=0)) == 2


# ---- prompts, Gemma parsing, evidence names ----

def test_jev_single_frame_prompt_is_the_question_alone():
    q = "Is anyone not wearing a high-visibility vest?"
    assert build_prompt(model_settings("jev"), q, 1) == q
    assert build_prompt(model_settings("jev"), q, 4).endswith(q) and "4 frames" in build_prompt(model_settings("jev"), q, 4)


def test_gemma_prompt_keeps_json_braces_and_question():
    pr = build_prompt(model_settings("gemma"), "Is anyone running?", 2)
    assert '{"triggered"' in pr and "Question: Is anyone running?" in pr and "2 frames" in pr
    assert "{lead_in}" not in pr and "{question}" not in pr


def test_gemma_parse():
    assert parse('{"triggered": true, "confidence": 0.8, "evidence": "x"}') == 0.8
    assert abs(parse('ok ```json\n{"triggered": false, "confidence": 0.9}\n```') - 0.1) < 1e-9
    assert parse("I think yes") is None
    assert parse('{"triggered": "yes", "confidence": 0.9}') is None
    assert parse('{"triggered": true, "confidence": 3}') is None


def test_evidence_name():
    assert evidence_name(2, 3.5, 0.916) == "e02_t0003.50_p0.92.jpg"


# ---- end to end, fake model ----

def fake_call(yes_times, calls):
    def call(image, prompt, model_id):
        calls.append(image)
        t = float(re.match(r"t(\d+\.\d+)", Path(image).name).group(1))
        return {"p_yes": 0.9 if t in yes_times else 0.1, "latency_s": 0.01, "in_tokens": 850, "model": model_id}
    return call


@needs_ffmpeg
def test_end_to_end_with_fake_model(tmp_path):
    v = make_video(tmp_path / "v.mp4", seconds=3.0)
    out, cache, calls = tmp_path / "out", tmp_path / "cache.jsonl", []
    r = ask.run(v, "Is it yes?", out, call=fake_call({1.0, 1.5, 2.5}, calls), cache_path=cache, quiet=True)
    assert r["answer"] == "yes" and len(calls) == 6
    assert [(e["start_s"], e["end_s"]) for e in r["events"]] == [(1.0, 2.5)]  # 2.0 is the one allowed gap
    assert sorted(p.name for p in (out / "evidence").iterdir()) == [
        "e01_t0001.00_p0.90.jpg", "e01_t0001.50_p0.90.jpg", "e01_t0002.50_p0.90.jpg", "strip.jpg"]
    rows = list(csv.DictReader(open(out / "timeline.csv")))
    assert [row["yes"] for row in rows] == ["0", "0", "1", "1", "0", "1"]
    assert json.loads((out / "result.json").read_text())["happened"] is True

    # Second run: everything comes from the cache.
    calls.clear()
    r2 = ask.run(v, "Is it yes?", out, call=fake_call({1.0, 1.5, 2.5}, calls), cache_path=cache, quiet=True)
    assert calls == [] and r2["new_calls"] == 0 and r2["events"] == r["events"]


@needs_ffmpeg
def test_no_answer_and_failed_calls(tmp_path):
    v = make_video(tmp_path / "v.mp4")

    def broken(image, prompt, model_id):
        raise RuntimeError("down")

    r = ask.run(v, "Q?", tmp_path / "o", call=broken, cache_path=tmp_path / "c.jsonl", quiet=True)
    assert r["answer"] == "incomplete" and r["failed_calls"] == 4
    assert not (tmp_path / "c.jsonl").exists()  # failures are not cached
    r = ask.run(v, "Q?", tmp_path / "o", call=fake_call(set(), []), cache_path=tmp_path / "c.jsonl", quiet=True)
    assert r["answer"] == "no" and r["evidence"] == []


@needs_ffmpeg
def test_request_cap_and_dry_run(tmp_path):
    v = make_video(tmp_path / "v.mp4")
    d = ask.run(v, "Q?", tmp_path / "o", dry_run=True, cache_path=tmp_path / "c.jsonl", quiet=True)
    assert d["new_calls"] == 4
    with pytest.raises(SystemExit, match="request cap"):
        ask.run(v, "Q?", tmp_path / "o", max_requests=2, call=fake_call(set(), []),
                cache_path=tmp_path / "c.jsonl", quiet=True)


@needs_ffmpeg
def test_four_frames_end_to_end(tmp_path):
    v = make_video(tmp_path / "v.mp4")
    calls = []
    r = ask.run(v, "Q?", tmp_path / "o", frames=4, call=fake_call({1.5}, calls), cache_path=tmp_path / "c.jsonl",
                quiet=True)
    with Image.open(calls[0]) as im:
        assert im.size == (1024, 768)
    assert r["evidence"] == ["evidence/e01_t0001.50_p0.90.jpg"]


@needs_ffmpeg
def test_retries_recover_from_a_flaky_model(tmp_path):
    v = make_video(tmp_path / "v.mp4")
    state = {"n": 0}

    def flaky(image, prompt, model_id):
        state["n"] += 1
        if state["n"] % 2:  # every first attempt fails
            raise RuntimeError("504")
        return {"p_yes": 0.1, "latency_s": 0.0, "in_tokens": 1}

    r = ask.run(v, "Q?", tmp_path / "o", call=flaky, cache_path=tmp_path / "c.jsonl", quiet=True, retries=1,
                retry_wait_s=0)
    assert r["failed_calls"] == 0 and r["answer"] == "no" and state["n"] == 8


def test_experiment_settings_change_one_thing_each():
    from video_ask.experiments import load, settings

    base = load()["baseline"]
    rows = settings(["all"])
    ids = [sid for _, sid, _ in rows]
    assert ids[0] == "base" and len(ids) == len(set(ids))
    for _, sid, s in rows[1:]:
        assert sum(s[k] != base[k] for k in base) == 1, sid
    assert len([s for _, sid, s in rows if sid == "gemma"][0]["clips"]) == 6
