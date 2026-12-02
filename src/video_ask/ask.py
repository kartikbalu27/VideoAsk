"""Run one video + one question: look -> ask -> decide -> save.

Writes to the output folder:
  result.json    question, model, settings, the yes/no answer and the events
  timeline.csv   every look with its P(yes)
  evidence/      the image the model saw for every yes look, captioned, plus strip.jpg
  frames/        the frames taken from the video (and looks/ for tiled images when --frames is 2 or 4,
                 or the person crops with --crop person; people.json then holds every frame's person boxes)
"""

from __future__ import annotations

import csv
import json
import shutil
import time
from pathlib import Path
from typing import Callable

from . import __version__, crop as person_crop, evidence, looks, models
from .cache import Cache, key
from .config import CACHE, ROOT, build_prompt, load_env, model_settings
from .events import build_events, event_of

EST_TOKENS_PER_TILE = 850  # Jev, one 512x384 image (Week 4)
NOTE = "P(yes) is the model's own score, not a calibrated probability."
TIMELINE_COLUMNS = ["time_s", "frame_times", "p_yes", "yes", "event", "cached", "latency_s", "in_tokens",
                    "cost_usd", "error", "image", "people"]
CROPS = ("none", "person")


def run(video: Path, question: str, out: Path, model: str = "jev", every: float = 0.5, frames: int = 1,
        cutoff: float = 0.7, crop: str = "none", max_gap: int = 1, max_requests: int = 300, dry_run: bool = False,
        call: Callable[[Path, str, str], dict] | None = None, cache_path: Path = CACHE, quiet: bool = False,
        retries: int = 0, retry_wait_s: float = 10.0) -> dict:
    """retries: extra attempts for a failed call (Gemma's free tier often returns 500/504), waiting
    retry_wait_s x attempt between them. A call that still fails is recorded and retried on the next run.
    crop="person": ask about each person found in the frame separately (see crop.py); the look's P(yes) is the
    highest of them, and a look with nobody found scores 0."""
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
    if crop not in CROPS:
        raise SystemExit(f"--crop must be one of {', '.join(CROPS)}")
    if crop == "person" and frames != 1:
        raise SystemExit("--crop person works with --frames 1 only")

    settings = model_settings(model)
    model_id = settings["model_id"]
    prompt = build_prompt(settings, question, frames)
    info = looks.probe(video)

    # Look. Clear only the folders this tool writes, so old settings don't leave stale files behind.
    for sub in ("frames", "looks", "evidence"):
        shutil.rmtree(out / sub, ignore_errors=True)
    (out / "people.json").unlink(missing_ok=True)
    frame_list = looks.extract_frames(video, out / "frames", every, full_size=crop == "person")
    if crop == "person":
        # [(t, [crop per person], [t])]; a look can have no images when nobody is found.
        look_list, people = person_crop.build_looks(frame_list, out / "looks", cache_path.parent / "person_boxes.jsonl")
        (out / "people.json").write_text(json.dumps(people, indent=1) + "\n")
    else:
        look_list = [(t, [img], ft) for t, img, ft in looks.build_looks(frame_list, frames, out / "looks")]

    cache = Cache(cache_path)
    keys = [[key(model_id, img, prompt) for img in imgs] for _, imgs, _ in look_list]
    new_keys = [k for ks in keys for k in ks if cache.get(k) is None]
    todo = len(new_keys)
    if dry_run:
        price = frames * EST_TOKENS_PER_TILE * settings["price_per_m_input_tokens"] / 1e6
        est = todo * price
        summary = {"looks": len(look_list), "new_calls": todo, "est_cost_usd": round(est, 5),
                   "new_keys": new_keys, "price_per_call": price}
        say(f"dry run: {len(look_list)} looks, {todo} new {model} calls, about ${est:.5f}")
        return summary
    if call is None:
        load_env()
        call = models.get(model)

    # Ask.
    t_start = time.perf_counter()
    rows, new_calls, failed, invalid, cost = [], 0, 0, 0, 0.0

    def answer(t: float, img: Path, k: str) -> tuple[dict | None, bool, str]:
        nonlocal new_calls, failed
        ans, err = cache.get(k), ""
        if ans is not None:
            return ans, True, ""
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
            return None, False, err
        cache.put(k, ans)
        return ans, False, ""

    frame_of = dict(frame_list)
    for (t, imgs, ftimes), ks in zip(look_list, keys):
        # One answer per image: one image normally, one per person with --crop person.
        got = [(img, *answer(t, img, k)) for img, k in zip(imgs, ks)]
        errs = [e for _, _, _, e in got if e]
        scored = []
        for img, ans, _, _ in got:
            if ans is not None and ans.get("p_yes") is None:
                invalid += 1
                errs.append("invalid answer")
            elif ans is not None:
                scored.append((ans["p_yes"], img))
        if not imgs:
            p, best, errs = 0.0, frame_of[t], ["no person found"]
        elif any(ans is None for _, ans, _, _ in got):
            p, best = None, imgs[0]  # a person not yet answered could be the "yes": retry before deciding
        elif scored:
            p, best = max(scored, key=lambda x: x[0])
        else:
            p, best = None, imgs[0]
        answered = [ans for _, ans, _, _ in got if ans is not None]
        c = sum((a.get("in_tokens") or 0) * settings["price_per_m_input_tokens"] / 1e6 for a in answered)
        cost += sum((a.get("in_tokens") or 0) * settings["price_per_m_input_tokens"] / 1e6
                    for _, a, was_cached, _ in got if a is not None and not was_cached)
        rows.append({"time_s": t, "frame_times": ";".join(f"{x:g}" for x in ftimes), "p_yes": p,
                     "yes": int(p is not None and p >= cutoff), "cached": int(all(c_ for _, _, c_, _ in got)),
                     "latency_s": round(sum(a.get("latency_s") or 0 for a in answered), 3) if answered else None,
                     "in_tokens": sum(a.get("in_tokens") or 0 for a in answered) if answered else None,
                     "cost_usd": round(c, 8), "error": "; ".join(dict.fromkeys(errs)),
                     "image": str(best.relative_to(out)), "people": len(imgs) if crop == "person" else "",
                     "_img": best, "_ftimes": ftimes})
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
        "question": question, "video": _shown_path(video), "answer": "yes" if happened else ("incomplete" if incomplete else "no"),
        "happened": happened, "events": [e.as_dict() for e in events],
        "highest_looks": [{"time_s": r["time_s"], "p_yes": round(r["p_yes"], 4)} for r in top],
        "model": model, "model_id": model_id,
        "settings": {"every_s": every, "frames": frames, "cutoff": cutoff, "crop": crop, "max_gap_looks": max_gap},
        "prompt": prompt, "looks": len(rows), "model_calls_all_looks": sum(len(i) for _, i, _ in look_list), "new_calls": new_calls, "failed_calls": failed,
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


def _shown_path(video: Path) -> str:
    """The video path for result.json: relative to the repo when it's inside it, so outputs don't carry local
    folder names (which include the user's name); otherwise as typed."""
    try:
        return str(video.resolve().relative_to(ROOT))
    except ValueError:
        return str(video)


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
