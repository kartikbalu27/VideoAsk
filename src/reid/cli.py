"""Part 2 command line: can Jev tell whether it's the same person?

    reid track [clip ...] [--redo]     run the detector with every tracker -> data/reid/<clip>/tracks_*.jsonl
    reid sheets [clip ...]             contact sheets with ByteTrack IDs, for labelling
    reid pieces <clip>                 list a clip's ByteTrack pieces (id, from, to)
    reid check-labels                  validate data/reid/clips.csv and every people.csv

With no clip names, track and sheets cover every clip in data/reid/clips.csv.
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    p = argparse.ArgumentParser(prog="reid", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd")
    t = sub.add_parser("track", help="run the detector with every tracker")
    t.add_argument("clips", nargs="*")
    t.add_argument("--redo", action="store_true", help="re-run even if the track file exists")
    s = sub.add_parser("sheets", help="contact sheets with ByteTrack IDs")
    s.add_argument("clips", nargs="*")
    pc = sub.add_parser("pieces", help="list a clip's ByteTrack pieces")
    pc.add_argument("clip")
    sub.add_parser("check-labels", help="validate the clip list and identity labels")
    a = p.parse_args(argv)

    from .data import clips

    every = [c["clip_id"] for c in clips()]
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
    else:
        p.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
