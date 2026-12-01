"""Command line.

    video-ask --video clip.mp4 --question "Is anyone not wearing a high-visibility vest?" [--out out/clip]
              [--model jev|gemma] [--every 0.5] [--frames 1|2|4] [--crop none|person] [--cutoff 0.7] [--dry-run]

    video-ask check-labels      validate data/clips.csv and every data/<clip>/labels.csv
    video-ask experiment A [B C D E F | all] [--dry-run] [--max-requests N]
                                run the Part 1 experiments in configs/experiments.yaml
    video-ask evaluate          score every experiment from the cache (no API calls) -> reports/part1.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

from . import __version__
from .config import FRAME_CHOICES
from .models import MODELS


def _ask_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="video-ask", description="Ask any video a plain yes/no question: did it "
                                "happen, when, how sure, and the frames that show it.")
    p.add_argument("--version", action="version", version=f"video-ask {__version__}")
    p.add_argument("--video", required=True, type=Path, help="any video file ffmpeg can read")
    p.add_argument("--question", required=True, help="a plain yes/no question, passed to the model unchanged")
    p.add_argument("--out", type=Path, help="output folder (default: out/<video name>)")
    p.add_argument("--model", choices=MODELS, default="jev", help="default: jev")
    p.add_argument("--every", type=float, default=0.5, help="seconds between looks (default: 0.5)")
    p.add_argument("--frames", type=int, choices=FRAME_CHOICES, default=1,
                   help="frames shown at once, tiled in time order (default: 1)")
    p.add_argument("--crop", choices=("none", "person"), default="none",
                   help="person: ask about each person found, cut out of the frame (needs the [crop] extra; "
                   "--frames 1 only). Default: none (the whole frame)")
    p.add_argument("--cutoff", type=float, default=0.7, help="a look is 'yes' when P(yes) >= this (default: 0.7)")
    p.add_argument("--max-gap", type=int, default=1, help="'no' looks allowed inside one event (default: 1)")
    p.add_argument("--max-requests", type=int, default=300, help="stop after this many new calls (default: 300)")
    p.add_argument("--dry-run", action="store_true", help="count new calls and cost; call nothing")
    return p


def main(argv: list[str] | None = None) -> int:
    import sys

    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["check-labels"]:
        from .labels import check

        ok, lines = check()
        print("\n".join(lines))
        print("PASS" if ok else "NOT PASSED (see FAIL / WAIT lines above)")
        return 0 if ok else 1
    if argv[:1] == ["evaluate"]:
        from .evaluate import main as evaluate

        return evaluate()
    if argv[:1] == ["experiment"]:
        from .experiments import run_all

        e = argparse.ArgumentParser(prog="video-ask experiment")
        e.add_argument("names", nargs="+", help="experiment letters from configs/experiments.yaml, or 'all'")
        e.add_argument("--dry-run", action="store_true", help="count new calls and cost; call nothing")
        e.add_argument("--max-requests", type=int, default=2500, help="stop after this many new calls in total")
        a = e.parse_args(argv[1:])
        return run_all(a.names, dry_run=a.dry_run, max_requests=a.max_requests)
    p = _ask_parser()
    if not argv:
        p.print_help()
        return 0
    a = p.parse_args(argv)
    from .ask import run

    out = a.out or Path("out") / a.video.stem
    run(a.video, a.question, out, model=a.model, every=a.every, frames=a.frames, cutoff=a.cutoff, crop=a.crop,
        max_gap=a.max_gap, max_requests=a.max_requests, dry_run=a.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
