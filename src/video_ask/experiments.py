"""Run the Part 1 experiments in configs/experiments.yaml over every clip in data/clips.csv.

    video-ask experiment A [B C D E F | all] [--dry-run]

Each setting's outputs go to out/experiments/<setting_id>/<clip_id>__<question_id>/ (git-ignored). The answers
live in the cache, so Step 4 can rebuild everything without calling anything.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from .ask import run, summary_line
from .config import CONFIGS, ROOT
from .labels import DATA, clips, questions

OUT = ROOT / "out" / "experiments"
EST_TOKENS = 850  # Jev, per 512x384 tile


def load() -> dict:
    return yaml.safe_load((CONFIGS / "experiments.yaml").read_text())


def setting_id(change: dict) -> str:
    if not change:
        return "base"
    names = {"model": "{v}", "crop": "crop_{v}"}
    return "_".join(names.get(k, "{k}{v}").format(k=k, v=v) for k, v in change.items())


def settings(names: list[str]) -> list[tuple[str, str, dict]]:
    """[(experiment, setting_id, full settings)] for the named experiments, in order, without duplicates.
    An experiment's optional `clips` and `questions` lists are passed along as settings["clips"] and
    settings["questions"] (None = all)."""
    cfg = load()
    if names == ["all"]:
        names = list(cfg["experiments"])
    out, seen = [], set()
    for n in names:
        if n not in cfg["experiments"]:
            raise SystemExit(f"unknown experiment {n!r}; configs/experiments.yaml has: {', '.join(cfg['experiments'])}")
        for change in cfg["experiments"][n]["settings"]:
            sid = setting_id(change)
            if sid not in seen:
                seen.add(sid)
                exp = cfg["experiments"][n]
                out.append((n, sid, {**cfg["baseline"], **change, "clips": exp.get("clips"),
                                     "questions": exp.get("questions")}))
    return out


def jobs() -> list[tuple[str, str, str]]:
    """[(clip_id, question_id, question text)] for every clip and each question it is asked."""
    qs = questions()
    return [(c["clip_id"], q, qs[q]["text"]) for c in clips() for q in c["questions"]]


def run_all(names: list[str], dry_run: bool = False, max_requests: int = 2500) -> int:
    todo = jobs()
    missing = [cid for cid, _, _ in todo if not (DATA / cid / "clip.mp4").exists()]
    if missing:
        raise SystemExit(f"clips not imported: {', '.join(missing)}. Run scripts/import_clips.py first.")
    total_new = total_failed = 0
    total_cost = 0.0
    planned: set[str] = set()  # dry run: a frame asked by an earlier setting is cached by the time this one runs
    for exp, sid, s in settings(names):
        print(f"\n== {exp} / {sid}: model {s['model']}, every {s['every']} s, frames {s['frames']}, cutoff {s['cutoff']}")
        new = failed = 0
        cost = 0.0
        subset = s["clips"]
        if subset:
            unknown = set(subset) - {cid for cid, _, _ in todo}
            if unknown:
                raise SystemExit(f"{exp}: clips not in data/clips.csv: {', '.join(sorted(unknown))}")
            print(f"  (only {len(subset)} clips: {', '.join(subset)})")
        if s["questions"]:
            print(f"  (only questions: {', '.join(s['questions'])})")
        for cid, qid, text in todo:
            if (subset and cid not in subset) or (s["questions"] and qid not in s["questions"]):
                continue
            out = OUT / sid / f"{cid}__{qid}"
            budget = max_requests - total_new
            r = run(DATA / cid / "clip.mp4", text, out, model=s["model"], every=s["every"], frames=s["frames"],
                    cutoff=s["cutoff"], crop=s["crop"], max_requests=budget, dry_run=dry_run, quiet=True,
                    retries=2 if s["model"] == "gemma" else 1)
            if dry_run:
                fresh = [k for k in r["new_keys"] if k not in planned]
                planned.update(fresh)
                new += len(fresh)
                cost += len(fresh) * r["price_per_call"]
                continue
            new += r["new_calls"]
            failed += r["failed_calls"] + r["invalid_answers"]
            cost += r["cost_usd_this_run"]
            total_new += r["new_calls"]
            print(f"  {cid:22s} {qid:5s} {summary_line(r)}")
        word = "would make" if dry_run else "made"
        print(f"  -> {word} {new} new calls, ${cost:.4f}" + ("" if dry_run else f", {failed} failed or invalid"))
        total_failed += failed
        total_cost += cost
    if dry_run:
        print(f"\nTotal: about ${total_cost:.4f}. Gemma is free but slow (about 7 s per call).")
        return 0
    print(f"\nTotal: {total_new} new calls, ${total_cost:.4f}, {total_failed} failed or invalid looks.")
    if total_failed:
        print("Re-run the same command to retry the failed calls (answers so far are cached).")
    return 0 if not total_failed else 1
