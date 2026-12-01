"""Run one video + one question: look -> ask -> decide -> save.

Writes to the output folder:
  result.json    question, model, settings, the yes/no answer and the events
  timeline.csv   every look with its P(yes)
  evidence/      the image the model saw for every yes look, captioned, plus strip.jpg
  frames/        the frames taken from the video (and looks/ for tiled images when --frames is 2 or 4)
"""

from __future__ import annotations

import csv
import json
import shutil
import time
from pathlib import Path
from typing import Callable

from . import __version__, evidence, looks, models
from .cache import Cache, key
from .config import CACHE, build_prompt, load_env, model_settings
from .events import build_events, event_of

EST_TOKENS_PER_TILE = 850  # Jev, one 512x384 image (Week 4)
NOTE = "P(yes) is the model's own score, not a calibrated probability."
TIMELINE_COLUMNS = ["time_s", "frame_times", "p_yes", "yes", "event", "cached", "latency_s", "in_tokens",
                    "cost_usd", "error", "image"]


def run(video: Path, question: str, out: Path, model: str = "jev", every: float = 0.5, frames: int = 1,
        cutoff: float = 0.7, max_gap: int = 1, max_requests: int = 300, dry_run: bool = False,
        call: Callable[[Path, str, str], dict] | None = None, cache_path: Path = CACHE, quiet: bool = False,
        retries: int = 0, retry_wait_s: float = 10.0) -> dict:
    """retries: extra attempts for a failed call (Gemma's free tier often returns 500/504), waiting
    retry_wait_s x attempt between them. A call that still fails is recorded and retried on the next run."""
    say = (lambda *a: None) if quiet else print
    video = Path(video)
    if not video.exists():
        raise SystemExit(f"video not found: {video}")
    if not question.strip():
        raise SystemExit("the question is empty")
    if every <= 0:
        raise SystemExit("--every must be above 0")
    if not 0 < cutoff <= 1:
        raise SystemExit("--cutoff must be between 0 and 1")

    settings = model_settings(model)
    model_id = settings["model_id"]
    prompt = build_prompt(settings, question, frames)
    info = looks.probe(video)

    # Look. Clear only the folders this tool writes, so old settings don't leave stale files behind.
    for sub in ("frames", "looks", "evidence"):
        shutil.rmtree(out / sub, ignore_errors=True)
    frame_list = looks.extract_frames(video, out / "frames", every)
    look_list = looks.build_looks(frame_list, frames, out / "looks")

    cache = Cache(cache_path)
    keys = [key(model_id, img, prompt) for _, img, _ in look_list]
    todo = sum(cache.get(k) is None for k in keys)
    if dry_run:
        tiles = frames * todo
        est = tiles * EST_TOKENS_PER_TILE * settings["price_per_m_input_tokens"] / 1e6
        summary = {"looks": len(look_list), "new_calls": todo, "est_cost_usd": round(est, 5),
                   "new_keys": [k for k in keys if cache.get(k) is None], "price_per_call": frames *
                   EST_TOKENS_PER_TILE * settings["price_per_m_input_tokens"] / 1e6}
        say(f"dry run: {len(look_list)} looks, {todo} new {model} calls, about ${est:.5f}")
        return summary
    if call is None:
        load_env()
        call = models.get(model)

    # Ask.
    t_start = time.perf_counter()
    rows, new_calls, failed, invalid, cost = [], 0, 0, 0, 0.0
    for (t, img, ftimes), k in zip(look_list, keys):
        ans, cached, err = cache.get(k), True, ""
        if ans is None:
            cached = False
            if new_calls >= max_requests:
                raise SystemExit(f"stopped: request cap of {max_requests} reached. Re-run to continue; "
                                 "answers so far are cached. Raise it with --max-requests.")
            new_calls += 1
            for attempt in range(retries + 1):
                try:
                    ans = call(img, prompt, model_id)
                    break
                except Exception as e:  # noqa: BLE001  record and move on; a re-run retries it
                    err = f"call failed: {type(e).__name__}"
                    if attempt < retries:
                        time.sleep(retry_wait_s * (attempt + 1))
            if ans is None:
                failed += 1
                say(f"  {t:7.2f} s: {model} {err}; will retry on the next run")
            else:
                err = ""
                cache.put(k, ans)
        p = None if ans is None else ans.get("p_yes")
        if ans is not None and p is None:
            invalid += 1
            err = "invalid answer"
        c = 0.0
        if ans is not None and ans.get("in_tokens"):
            c = ans["in_tokens"] * settings["price_per_m_input_tokens"] / 1e6
            if not cached:
                cost += c
        rows.append({"time_s": t, "frame_times": ";".join(f"{x:g}" for x in ftimes), "p_yes": p,
                     "yes": int(p is not None and p >= cutoff), "cached": int(cached),
                     "latency_s": None if ans is None else round(ans.get("latency_s") or 0, 3),
                     "in_tokens": None if ans is None else ans.get("in_tokens"), "cost_usd": round(c, 8),
                     "error": err, "image": str(img.relative_to(out)), "_img": img, "_ftimes": ftimes})
    seconds = time.perf_counter() - t_start

    # Decide.
    events = build_events([(r["time_s"], r["p_yes"]) for r in rows], cutoff, max_gap)
    for r in rows:
        r["event"] = event_of(r["time_s"], events) if r["yes"] else None

    # Save.
    label = f"{model} ({model_id})"
    yes_looks = [{"time_s": r["time_s"], "p_yes": r["p_yes"], "event": r["event"], "image": r["_img"],
                  "frame_times": r["_ftimes"]} for r in rows if r["yes"]]
    ev_files = evidence.save(yes_looks, out / "evidence", label)
    with open(out / "timeline.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=TIMELINE_COLUMNS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({**r, "p_yes": "" if r["p_yes"] is None else round(r["p_yes"], 4)})

    scored = [r for r in rows if r["p_yes"] is not None]
    top = sorted(scored, key=lambda r: -r["p_yes"])[:3]
    happened = bool(events)
    incomplete = not happened and (failed + invalid) > 0
    result = {
        "question": question, "video": str(video), "answer": "yes" if happened else ("incomplete" if incomplete else "no"),
        "happened": happened, "events": [e.as_dict() for e in events],
        "highest_looks": [{"time_s": r["time_s"], "p_yes": round(r["p_yes"], 4)} for r in top],
        "model": model, "model_id": model_id,
        "settings": {"every_s": every, "frames": frames, "cutoff": cutoff, "max_gap_looks": max_gap},
        "prompt": prompt, "looks": len(rows), "new_calls": new_calls, "failed_calls": failed,
        "invalid_answers": invalid, "cost_usd_this_run": round(cost, 6),
        "cost_usd_all_looks": round(sum(r["cost_usd"] for r in rows), 6), "seconds": round(seconds, 1),
        "video_fps": info.fps, "variable_frame_rate": info.variable_rate,
        "evidence": [f"evidence/{n}" for n in ev_files], "note": NOTE, "tool": f"video-ask {__version__}",
    }
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    say(summary_line(result))
    if info.variable_rate:
        say("  warning: the video has a variable frame rate, so look times may be slightly off.")
    if failed or invalid:
        say(f"  warning: {failed} failed calls and {invalid} invalid answers; re-run to retry the failed ones.")
    say(f"  {len(rows)} looks, {new_calls} new calls, ${cost:.5f}, {seconds:.1f} s -> {out}")
    return result


def summary_line(r: dict) -> str:
    who = r["model"].capitalize()
    if r["happened"]:
        spans = ", ".join(f"{e['start_s']:g}-{e['end_s']:g} s (peak {e['peak_p_yes']:.2f}, mean "
                          f"{e['mean_p_yes']:.2f}, {e['yes_looks']} looks)" for e in r["events"])
        n = len(r["events"])
        return f"YES ({who}): {n} event{'s' if n > 1 else ''} at {spans}"
    hi = r["highest_looks"][0] if r["highest_looks"] else None
    best = f"highest P(yes) {hi['p_yes']:.2f} at {hi['time_s']:g} s" if hi else "no answers"
    word = "INCOMPLETE" if r["answer"] == "incomplete" else "NO"
    return f"{word} ({who}): no look reached {r['settings']['cutoff']:g}; {best}"
