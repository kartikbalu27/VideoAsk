"""Step 4: reports/part2.md, rebuilt from the track files, the labels and the gate's cached answers (no model calls).

The free methods (plain ByteTrack, Week 4 stitching as delivered and with any gap, BoT-SORT + re-ID at the defaults
and with a long buffer) are scored on every reappearance and newcomer in the easy clips. Jev wasn't run as a linker:
it failed the easy-case gate (Step 2), so the experiment stopped there, as the brief says.
"""

from __future__ import annotations

import csv
import math
from collections import Counter

from . import methods, score
from .data import DATA, clips, config, pieces, read_people, read_tracks
from .gate import PASS_RULE, RESULTS as GATE_CSV

REPORT = DATA.parent.parent / "reports" / "part2.md"
METHODS = [("bytetrack", "Plain ByteTrack (floor)"),
           ("week4", "Week 4 stitching, as delivered (2 s)"),
           ("week4_any", "Week 4 stitching, any gap"),
           ("botsort", "BoT-SORT + re-ID (defaults)"),
           ("botsort_long", "BoT-SORT + re-ID (30 s buffer)")]
SHOW = {"correct": "✅ correct", "mixup": "❌ mix-up", "missed": "⚠️ missed", "new_ok": "✅ kept new",
        "new_mixup": "❌ joined wrongly"}


def run_methods(cid: str) -> tuple[list, dict[str, list[score.Scored]]]:
    d = DATA / cid
    frames = read_tracks(d / "tracks_bytetrack.jsonl")
    segs = read_people(d / "people.csv")
    ps = pieces(frames)
    cfg = config()["week4"]
    ident = {"bytetrack": score.seg_identity_from_tracks(segs, methods.floor(ps)),
             "week4": score.seg_identity_from_tracks(segs, methods.week4(frames, cfg)),
             "week4_any": score.seg_identity_from_tracks(segs, methods.week4(frames, cfg, gap_s=math.inf))}
    for name in ("botsort", "botsort_long"):
        ident[name] = methods.botsort_segments(segs, frames, read_tracks(d / f"tracks_{name}.jsonl"))
    return segs, {m: score.score(segs, ident[m]) for m, _ in METHODS}


def _gate_rows() -> list[dict]:
    return list(csv.DictReader(open(GATE_CSV))) if GATE_CSV.exists() else []


def build() -> str:
    ids = [c["clip_id"] for c in clips() if c["kind"] == "easy"]
    results = {cid: run_methods(cid) for cid in ids}
    md = ["# Part 2 results: can Jev tell whether it's the same person?",
          "",
          "Rebuilt by `reid evaluate` from the committed track files, labels and cached Jev answers, with no model "
          "calls. Clips: the three easy ones (`e1`–`e3`, two people dressed very differently in each); the other "
          "eight planned clips are deferred (no Flow credits). These are exploratory results on 3 reappearances: "
          "direction, not proof.",
          ""]

    # ---- the gate ----
    rows = _gate_rows()
    md += ["## 1. Easy-case gate (Step 2): **FAIL**, so the experiment stopped here", ""]
    if rows:
        c = PASS_RULE["cutoff"]
        md += [f"Jev was shown two cut-outs side by side and asked: \"{config()['jev']['prompts']['crop']}\" "
               f"{len(rows)} pairs: views of the person before they disappeared against views after they came back "
               "(\"same\"), and the other person at the same moments against the same \"after\" views "
               "(\"different\"). Full report: [`part2_gate.md`](part2_gate.md).",
               "",
               f"| Clip | What happens | Same person: right at {c} | P(same), same person | "
               f"Different people: right at {c} | P(same), different people |",
               "|---|---|---|---|---|---|"]
        what = {"e1_behind_stack": "walks behind a stack", "e2_crossing": "hidden by the other person passing",
                "e3_leave_return": "leaves the frame, comes back facing the other way"}
        for cid in ids:
            s = [float(r["p_same"]) for r in rows if r["clip"] == cid and r["kind"] == "same" and r["p_same"]]
            d = [float(r["p_same"]) for r in rows if r["clip"] == cid and r["kind"] == "different" and r["p_same"]]
            if not s:
                continue
            md.append(f"| `{cid}` | {what.get(cid, '')} | {sum(x >= c for x in s)}/{len(s)} | "
                      f"{min(s):.2f}–{max(s):.2f} | {sum(x < c for x in d)}/{len(d)} | {min(d):.2f}–{max(d):.2f} |")
        s_all = [float(r["p_same"]) for r in rows if r["kind"] == "same" and r["p_same"]]
        d_all = [float(r["p_same"]) for r in rows if r["kind"] == "different" and r["p_same"]]
        md += ["",
               f"- **No mix-ups:** every \"different\" pair scored {max(d_all):.2f} or below.",
               f"- **Every failure is a missed match:** {sum(x < c for x in s_all)} of {len(s_all)} \"same\" pairs "
               f"scored below {c}. Jev recognised the woman in `e2`, seen side-on before and after, every time, but "
               "not the man in `e3`, seen from behind as he left and from the front carrying a box when he came "
               "back, nor (about half the time) the man in `e1` when he was partly hidden by the stack.",
               f"- **No cut-off would have passed:** the lowest \"same\" score ({min(s_all):.2f}) is below the "
               f"highest \"different\" score ({max(d_all):.2f}).",
               "- **So Jev wasn't run as a re-joining method,** and experiments B (whole frame), C (more "
               "pictures) and E (cut-off) weren't run. Whether a whole frame or several pictures would have "
               "rescued Jev is untested.",
               ""]
    else:
        md += ["No gate results yet: run `reid gate`.", ""]

    # ---- the free methods ----
    md += ["## 2. The free methods on the 3 reappearances", "",
           "Every method re-joins the same ByteTrack pieces (one detector: YOLO11n-pose, 1280 px, confidence 0.25). "
           "BoT-SORT runs as its own tracker on the same detector and is matched to the pieces by box overlap "
           "(IoU ≥ 0.5). Outcomes: ✅ correct re-join, ❌ mix-up (joined to the wrong person), ⚠️ missed (treated "
           "as a new person).", ""]
    hdr = "| Clip | Event | Gap | " + " | ".join(n for _, n in METHODS) + " |"
    md += [hdr, "|" + "---|" * (3 + len(METHODS))]
    totals = {m: Counter() for m, _ in METHODS}
    for cid in ids:
        segs, by_m = results[cid]
        first = by_m[METHODS[0][0]]
        for k, sc in enumerate(first):
            cells = []
            for m, _ in METHODS:
                o = by_m[m][k].outcome
                totals[m][o] += 1
                cells.append(SHOW[o])
            gap = "–" if sc.gap_s is None else f"{sc.gap_s:.2f} s"
            md.append(f"| `{cid}` | {sc.seg.event} ({sc.truth}) | {gap} | " + " | ".join(cells) + " |")
    md += ["| **Total** | | | " + " | ".join(
        f"{t['correct']} right, {t['mixup']} mix-ups, {t['missed']} missed" for t in totals.values()) + " |", ""]
    md += ["- **Week 4's stitching** re-joins only someone who reappears within 2 s and 0.75 standing heights of "
           "where they were lost. With any gap allowed, distance still decides.",
           "- **BoT-SORT** kept the woman's ID through the crossing in `e2`, which ByteTrack lost. It missed `e1` and "
           "`e3`, and the 30 s buffer changed nothing: its output was identical to the defaults. In Ultralytics' "
           "BoT-SORT, appearance is compared only for a lost person whose *predicted* box still overlaps the new "
           "detection (IoU ≥ 0.5, `proximity_thresh`). After a 2–3 s disappearance, the motion prediction has "
           "drifted away from where the person reappears, so their appearance is never consulted, however long "
           "they're kept. Its re-ID features also come from the detector, not a dedicated re-ID model (gap 54).",
           "- 3 reappearances with clearly different clothes are far too few to rank these methods; they show "
           "whether each method handles each kind of disappearance at all.",
           ""]

    # ---- what wasn't tested ----
    md += ["## 3. Not tested (deferred until there are Flow credits)", "",
           "- **Look-alikes** (`l1`–`l5`: same uniform, one small difference). The case that matters most for "
           "mix-ups.",
           "- **Gaps of about 5 s** (`g1`, `g2`, experiment D).",
           "- **A fall behind boxes with three people** (`f1`).",
           "- **How published and sports trackers handle reappearances,** and the experiments that would come from it.",
           "",
           "Prompts for all of these are in `docs/CLIP_PLAN_PART2.md`. Since Jev already fails the easy cases, they "
           "matter mainly for comparing the free methods, or for testing a different model or view later.",
           ""]
    text = "\n".join(md) + "\n"
    REPORT.write_text(text)
    return text
