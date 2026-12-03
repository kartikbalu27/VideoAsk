"""Part 2 command line: can Jev tell whether it's the same person?

    reid import                        copy the Flow clips into data/reid/<clip>/clip.mp4
    reid track [clip ...] [--redo]     run the detector with every tracker -> data/reid/<clip>/tracks_*.jsonl
    reid sheets [clip ...]             contact sheets with ByteTrack IDs, for labelling
    reid pieces <clip>                 list a clip's ByteTrack pieces (id, from, to)
    reid check-labels                  validate data/reid/clips.csv and every people.csv
    reid evaluate                      Step 4: reports/part2.md from tracks, labels and cached answers (no calls)
    reid gate [--dry-run]              Step 2: Jev on same / different pairs from the easy clips -> reports/part2_gate.md

With no clip names, track and sheets cover every clip in data/reid/clips.csv.
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    p = argparse.ArgumentParser(prog="reid", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("import", help="copy the Flow clips into data/reid/<clip>/clip.mp4")
    t = sub.add_parser("track", help="run the detector with every tracker")
    t.add_argument("clips", nargs="*")
    t.add_argument("--redo", action="store_true", help="re-run even if the track file exists")
    s = sub.add_parser("sheets", help="contact sheets with ByteTrack IDs")
    s.add_argument("clips", nargs="*")
    pc = sub.add_parser("pieces", help="list a clip's ByteTrack pieces")
    pc.add_argument("clip")
    sub.add_parser("check-labels", help="validate the clip list and identity labels")
    sub.add_parser("evaluate", help="rebuild reports/part2.md (no model calls)")
    g = sub.add_parser("gate", help="the easy-case gate (calls Jev; cached)")
    g.add_argument("--dry-run", action="store_true", help="count the calls needed; call nothing")
    g.add_argument("--max-requests", type=int, default=300)
    a = p.parse_args(argv)

    from .data import clips

    every = [c["clip_id"] for c in clips()]
    if a.cmd == "import":
        import shutil
        from pathlib import Path

        from .data import DATA

        src_dir = Path.home() / "Documents" / "Fortune AI Docs" / "Week 5" / "Clips" / "Part 2"
        missing = []
        for cid in every:
            dest, src = DATA / cid / "clip.mp4", src_dir / f"{cid}.mp4"
            if dest.exists():
                continue
            if not src.exists():
                missing.append(cid)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            print(f"  copied {cid}")
        print(f"{len(every) - len(missing)} of {len(every)} clips in place" +
              (f"; missing from Clips/Part 2: {', '.join(missing)}" if missing else ""))
        return 0 if not missing else 1
    if a.cmd == "track":
        from .tracking import track_clips

        track_clips(a.clips or every, redo=a.redo)
    elif a.cmd == "sheets":
        from .sheets import sheet

        for cid in a.clips or every:
            print(f"  {cid}: {sheet(cid)}")
    elif a.cmd == "pieces":
        from .sheets import piece_table

        print("\n".join(piece_table(a.clip)))
    elif a.cmd == "check-labels":
        from .data import check

        ok, lines = check()
        print("\n".join(lines))
        print("PASS" if ok else "NOT PASSED (see FAIL / WAIT lines above)")
        return 0 if ok else 1
    elif a.cmd == "evaluate":
        from .evaluate import REPORT, build

        build()
        print(f"wrote {REPORT.relative_to(REPORT.parents[1])}")
    elif a.cmd == "gate":
        from .gate import all_pairs, judge, write_report

        pairs = all_pairs()
        stats = judge(pairs, dry_run=a.dry_run, max_requests=a.max_requests)
        n_same = sum(p.kind == "same" for p in pairs)
        if a.dry_run:
            print(f"{len(pairs)} pairs ({n_same} same, {len(pairs) - n_same} different); "
                  f"{stats['new_calls']} not cached yet (about ${stats['new_calls'] * 1700 * 0.042 / 1e6:.4f})")
            return 0
        result = write_report(pairs, stats)
        print(f"{len(pairs)} pairs; {stats['new_calls']} new calls ({stats['failed']} failed), ${stats['cost']:.4f}")
        print(f"gate: {result}  -> reports/part2_gate.md")
        return 0 if result == "PASS" else 1
    else:
        p.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
