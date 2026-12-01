"""Step 4: score every experiment setting against the labels, from the cache only, and write reports/part1.md.

    video-ask evaluate

Nothing is called: every setting is re-run with a request cap of 0, so a missing answer stops the evaluation
("run the experiment first") instead of calling an API. Running it twice gives identical numbers.

Scoring (per clip and question; "slack" is 0.5 s):
  events       an event is a run of yes looks (see events.py). Events lying wholly inside an `unclear` interval
               are ignored.
  answer       the clip's answer is "yes" if any counted event remains. It's right if that matches whether
               the clip has any `yes` interval.
  caught       a labelled yes interval is caught if a counted event overlaps it (with slack).
  false event  a counted event that overlaps no yes interval (with slack).
  start error  first overlapping event's start minus the interval's labelled start (negative = early).
  evidence     share of saved evidence frames (yes looks) inside a yes interval; looks in `unclear` are left out.
  looks        look-by-look accuracy against the labels, `unclear` looks left out (appendix).
  no person    with --crop person: looks inside a yes period where the detector found nobody (so the model
               was never asked).
"""

from __future__ import annotations

import csv
import json
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .ask import run
from .config import ROOT
from .experiments import OUT, jobs, load, settings
from .labels import DATA, Interval, read_labels

SLACK = 0.5
LATE_S = 1.0  # a catch that starts later than this is also listed as a failure
REPORTS = ROOT / "reports"
FAIL_DIR = REPORTS / "failures"


@dataclass
class ClipScore:
    setting: str
    clip: str
    question: str
    truth: bool
    answer: bool
    yes_intervals: int
    caught: int
    false_events: int
    start_errors: list[float]
    evidence_in: int
    evidence_scored: int
    looks_right: int
    looks_scored: int
    yes_looks_hit: int
    yes_looks: int
    no_person_yes_looks: int
    calls: int
    cost_usd: float
    seconds: float
    events: list[dict] = field(default_factory=list)
    timeline: list[tuple[float, float | None]] = field(default_factory=list)

    @property
    def right(self) -> bool:
        return self.truth == self.answer


def _overlaps(a0, a1, b0, b1, slack=0.0) -> bool:
    return a0 <= b1 + slack and a1 >= b0 - slack


def _inside(t: float, ivs: list[Interval]) -> bool:
    return any(iv.start_s <= t <= iv.end_s for iv in ivs)


def score(setting: str, clip: str, q: str, result: dict, labels: list[Interval]) -> ClipScore:
    yes = [iv for iv in labels if iv.question_id == q and iv.kind == "yes"]
    unclear = [iv for iv in labels if iv.question_id == q and iv.kind == "unclear"]
    events = [e for e in result["events"]
              if not any(u.start_s <= e["start_s"] and e["end_s"] <= u.end_s for u in unclear)]
    caught, errors = 0, []
    for iv in yes:
        hits = [e for e in events if _overlaps(e["start_s"], e["end_s"], iv.start_s, iv.end_s, SLACK)]
        if hits:
            caught += 1
            errors.append(min(e["start_s"] for e in hits) - iv.start_s)
    false = sum(not any(_overlaps(e["start_s"], e["end_s"], iv.start_s, iv.end_s, SLACK) for iv in yes)
                for e in events)
    timeline = result["_timeline"]
    ev_in = ev_scored = right = scored = yes_hit = yes_n = 0
    people = result.get("_people", {})
    no_person = sum(people.get(t) == 0 for t, _ in timeline if _inside(t, yes))
    for t, p in timeline:
        if _inside(t, unclear) and not _inside(t, yes):
            continue
        truth_t = _inside(t, yes)
        if p is not None:
            scored += 1
            right += (p >= result["settings"]["cutoff"]) == truth_t
            if truth_t:
                yes_n += 1
                yes_hit += p >= result["settings"]["cutoff"]
            if p >= result["settings"]["cutoff"]:
                ev_scored += 1
                ev_in += truth_t
    return ClipScore(setting, clip, q, truth=bool(yes), answer=bool(events), yes_intervals=len(yes), caught=caught,
                     false_events=false, start_errors=errors, evidence_in=ev_in, evidence_scored=ev_scored,
                     looks_right=right, looks_scored=scored, yes_looks_hit=yes_hit, yes_looks=yes_n,
                     no_person_yes_looks=no_person,
                     calls=result.get("model_calls_all_looks", result["looks"]),
                     cost_usd=result["cost_usd_all_looks"], seconds=result["_seconds"], events=events,
                     timeline=timeline)


def _replay(s: dict, sid: str, clip: str, q: str, text: str) -> dict:
    out = OUT / sid / f"{clip}__{q}"
    try:
        r = run(DATA / clip / "clip.mp4", text, out, model=s["model"], every=s["every"], frames=s["frames"],
                cutoff=s["cutoff"], crop=s.get("crop", "none"), max_requests=0, quiet=True)
    except SystemExit as e:
        raise SystemExit(f"{sid} / {clip}: answers missing from the cache ({e}). Run that experiment first.") from None
    rows = list(csv.DictReader(open(out / "timeline.csv")))
    r["_timeline"] = [(float(x["time_s"]), float(x["p_yes"]) if x["p_yes"] else None) for x in rows]
    r["_people"] = {float(x["time_s"]): int(x["people"]) for x in rows if x.get("people")}
    r["_seconds"] = sum(float(x["latency_s"] or 0) for x in rows)
    return r


def collect() -> tuple[list[tuple[str, str, dict]], list[ClipScore]]:
    rows = settings(["all"])
    scores = []
    for _, sid, s in rows:
        for clip, q, text in jobs():
            if (s["clips"] and clip not in s["clips"]) or (s["questions"] and q not in s["questions"]):
                continue
            r = _replay(s, sid, clip, q, text)
            scores.append(score(sid, clip, q, r, read_labels(clip)))
    return rows, scores


# ---------- report ----------

def _fmt_err(errs: list[float]) -> str:
    return f"{statistics.median(errs):+.2f}" if errs else "–"


def _pct(a: int, n: int) -> str:
    return f"{100 * a / n:.0f}%" if n else "–"


def _agg(cs: list[ClipScore]) -> dict:
    errs = [e for c in cs for e in c.start_errors]
    ev_s = sum(c.evidence_scored for c in cs)
    n = len(cs)
    return {
        "clips": n,
        "answer": f"{sum(c.right for c in cs)}/{n}",
        "caught": f"{sum(c.caught for c in cs)}/{sum(c.yes_intervals for c in cs)}",
        "false": str(sum(c.false_events for c in cs)),
        "false_clips": f"{sum(c.false_events > 0 for c in cs if not c.truth)}/{sum(not c.truth for c in cs)}",
        "err": _fmt_err(errs),
        "evidence": f"{100 * sum(c.evidence_in for c in cs) / ev_s:.0f}% of {ev_s}" if ev_s else "–",
        "looks": f"{100 * sum(c.looks_right for c in cs) / max(1, sum(c.looks_scored for c in cs)):.0f}%",
        "yes_looks": _pct(sum(c.yes_looks_hit for c in cs), sum(c.yes_looks for c in cs)),
        "no_looks": _pct(sum(c.looks_right - c.yes_looks_hit for c in cs),
                         sum(c.looks_scored - c.yes_looks for c in cs)),
        "calls": f"{sum(c.calls for c in cs) / n:.0f}",
        "cost": f"{1000 * sum(c.cost_usd for c in cs) / n:.3f}",
        "secs": f"{sum(c.seconds for c in cs) / n:.1f}",
    }


def _label(sid: str, s: dict) -> str:
    return "baseline" if sid == "base" else sid.replace("every", "every ").replace("frames", "frames ").replace(
        "cutoff", "cut-off ").replace("gemma", "Gemma").replace("crop_person", "person crop")


def failure_strip(c: ClipScore, labels: list[Interval], dest: Path) -> None:
    """Every look of one clip as a thumbnail with its P(yes); border green = labelled yes, amber = unclear."""
    frames_dir = OUT / c.setting / f"{c.clip}__{c.question}" / "frames"
    yes = [iv for iv in labels if iv.question_id == c.question and iv.kind == "yes"]
    unclear = [iv for iv in labels if iv.question_id == c.question and iv.kind == "unclear"]
    people_file = frames_dir.parent / "people.json"
    people = json.loads(people_file.read_text()) if people_file.exists() else {}
    font = ImageFont.load_default(size=14)
    tw, th, cols = 192, 144, 7
    thumbs = []
    for t, p in c.timeline:
        with Image.open(frames_dir / f"t{t:07.2f}.jpg") as im:
            sx, sy = tw / im.width, th / im.height
            im = im.convert("RGB").resize((tw, th))
        for b in people.get(f"{t:g}", []):  # --crop person: the boxes that were cut out, in cyan
            ImageDraw.Draw(im).rectangle([b[0] * sx, b[1] * sy, b[2] * sx, b[3] * sy], outline=(0, 220, 255), width=2)
        colour = (40, 170, 70) if _inside(t, yes) else (230, 160, 0) if _inside(t, unclear) else (90, 90, 90)
        cell = Image.new("RGB", (tw + 6, th + 26), colour)
        cell.paste(im, (3, 3))
        d = ImageDraw.Draw(cell)
        mark = "  YES" if p is not None and p >= 0.7 else ""
        d.text((5, th + 6), f"{t:.1f}s  P {'–' if p is None else f'{p:.2f}'}{mark}", fill="white", font=font)
        thumbs.append(cell)
    rows = -(-len(thumbs) // cols)
    sheet = Image.new("RGB", (cols * (tw + 6), rows * (th + 26)), "black")
    for i, im in enumerate(thumbs):
        r, k = divmod(i, cols)
        sheet.paste(im, (k * (tw + 6), r * (th + 26)))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=80)


def write_report(rows, scores: list[ClipScore]) -> Path:
    cfg = load()
    by = {}
    for c in scores:
        by.setdefault((c.setting, c.question), []).append(c)
    qs = list(dict.fromkeys(c.question for c in scores))
    sids = {sid: s for _, sid, s in rows}
    base_clips = [c for c in scores if c.setting == "base"]
    L = []
    L.append("# Part 1 results: asking videos plain questions")
    L.append("")
    L.append("*Generated by `video-ask evaluate` from the answer cache; no model was called. "
             "Re-running it gives identical numbers.*")
    L.append("")
    L.append("**These results are exploratory.** The same 22 clips were used to explore and to pick defaults; "
             "there is no held-out set. Most clips are AI-generated (Flow). One clip moves a rate by 10–30 points.")
    L.append("")
    L.append("## Test set")
    L.append("| Question | Wording | Clips | With a 'yes' period | Look-alike 'no' |")
    L.append("|---|---|---|---|---|")
    from .labels import clips as clip_rows, questions as qdefs
    meta = {r["clip_id"]: r for r in clip_rows()}
    qd = qdefs()
    for q in qs:
        cs = [c for c in base_clips if c.question == q]
        look = sum(meta[c.clip]["lookalike"] == "yes" for c in cs)
        L.append(f"| `{q}` | {qd[q]['text']} | {len(cs)} | {sum(c.truth for c in cs)} | {look} |")
    L.append("")
    b = cfg["baseline"]
    L.append(f"**Baseline:** {b['model'].capitalize()}, one look every {b['every']} s, {b['frames']} frame per look, "
             f"cut-off {b['cutoff']}. Each experiment changes one thing.")
    L.append("")
    L.append("**Columns.** *Answer right*: clips where yes/no matches the labels. *Yes periods caught*: labelled "
             "'yes' periods overlapped by an event (0.5 s slack). *False alarms*: 'no' clips with at least one "
             "event outside any 'yes' period. *Start error*: median of event start minus labelled start, in "
             "seconds (negative = early). *Evidence*: share of saved 'yes' frames that really are inside a 'yes' "
             "period. *Calls/clip*: looks per 10 s clip. *$ per 1000 clips*: model cost for 1000 such clips. *Model "
             "s/clip*: total model response time per clip, calls made one after another. `unclear` periods "
             "(e.g. mid-fall) are left out of every column.")
    L.append("")
    for name, exp in cfg["experiments"].items():
        exp_sids = [sid for e, sid, _ in rows if e == name]
        L.append(f"## {name}. {exp['title']}")
        if exp.get("questions"):
            L.append(f"*Run on the {' and '.join(f'`{q}`' for q in exp['questions'])} questions only: the others "
                     "aren't about a person, so a person crop can't answer them (gap 49).*")
        if exp.get("clips"):
            L.append(f"*Run on {len(exp['clips'])} clips only: {', '.join(f'`{c}`' for c in exp['clips'])}. "
                     "Chosen because Jev struggled or was borderline on them, so this is not an overall comparison "
                     "(gap 47). The baseline rows below use the same clips.*")
        L.append("")
        L.append("| Question | Setting | Answer right | Yes periods caught | False alarms ('no' clips) | "
                 "Start error (s) | Evidence | Calls/clip | $ per 1000 clips | Model s/clip |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for q in qs:
            if exp.get("questions") and q not in exp["questions"]:
                continue
            for sid in (["base"] if name != "A" else []) + exp_sids:
                cs = by.get((sid, q), [])
                if exp.get("clips"):
                    cs = [c for c in by.get((sid, q), []) if c.clip in exp["clips"]]
                if not cs:
                    continue
                a = _agg(cs)
                lab = _label(sid, sids[sid]) if sid != "base" else "baseline"
                L.append(f"| `{q}` | {lab} | {a['answer']} | {a['caught']} | {a['false_clips']} | {a['err']} | "
                         f"{a['evidence']} | {a['calls']} | {a['cost']} | {a['secs']} |")
        if any(sids[sid].get("crop", "none") != "none" for sid in exp_sids):
            L.append("")
            L.append("**Looks with nobody found:** looks inside a labelled 'yes' period where the detector found no "
                     "person, so the model was never asked (counted as 'no'). This doesn't count frames where some "
                     "people were found but not the one that matters (e.g. the distant worker in "
                     "`m3_distant_no_vest`, gap 50): the labels are per clip, not per person.")
            L.append("")
            for q in qs:
                for sid in exp_sids:
                    cs = by.get((sid, q), [])
                    if cs:
                        n = sum(c.no_person_yes_looks for c in cs)
                        tot = sum(c.yes_looks for c in cs)
                        who = ", ".join(f"`{c.clip}` {c.no_person_yes_looks}" for c in cs if c.no_person_yes_looks)
                        L.append(f"- `{q}`: {n} of {tot}" + (f" ({who})" if who else ""))
        L.append("")
    # per-clip grid
    L.append("## Every clip under every setting")
    L.append("✓ = right answer, ✗ = wrong. Y/N is the tool's answer. A blank cell means the setting wasn't run on "
             "that clip.")
    L.append("")
    order = [sid for _, sid, _ in rows]
    L.append("| Clip | Q | Truth | " + " | ".join(_label(s, sids[s]) for s in order) + " |")
    L.append("|---|---|---|" + "---|" * len(order))
    idx = {(c.setting, c.clip, c.question): c for c in scores}
    for c0 in base_clips:
        cells = []
        for sid in order:
            c = idx.get((sid, c0.clip, c0.question))
            cells.append("" if c is None else f"{'Y' if c.answer else 'N'} {'✓' if c.right else '✗'}")
        L.append(f"| `{c0.clip}` | {c0.question} | {'yes' if c0.truth else 'no'} | " + " | ".join(cells) + " |")
    L.append("")
    # failures
    L.append("## Failures at the baseline, with Gemma and with the person crop")
    L.append(f"Wrong answers, missed or false events, and catches that start more than {LATE_S:g} s late. "
             "Each strip shows every look with its P(yes). Border: green = labelled 'yes', amber = `unclear`, grey "
             "= 'no'. With the person crop, the cut-out boxes are drawn in cyan.")
    L.append("")
    if FAIL_DIR.exists():
        for old in FAIL_DIR.glob("*.jpg"):
            old.unlink()
    for c in scores:
        if c.setting not in ("base", "gemma", "crop_person"):
            continue
        missed = c.yes_intervals - c.caught
        late = [e for e in c.start_errors if e > LATE_S]
        if c.right and not missed and not c.false_events and not late:
            continue
        what = []
        if late:
            what.append(f"first 'yes' {max(late):.2f} s after the labelled start; only {c.yes_looks_hit} of "
                        f"{c.yes_looks} looks in the 'yes' period reached the cut-off")
        if missed:
            what.append(f"missed {missed} 'yes' period{'s' if missed > 1 else ''}")
        if c.false_events:
            what.append(f"{c.false_events} false event{'s' if c.false_events > 1 else ''}")
        if not c.right and not what:
            what.append("wrong answer")
        dest = FAIL_DIR / f"{c.clip}__{c.question}__{c.setting}.jpg"
        failure_strip(c, read_labels(c.clip), dest)
        peak = max((p for _, p in c.timeline if p is not None), default=0)
        L.append(f"- **`{c.clip}`** ({c.question}, {_label(c.setting, sids[c.setting])}): {', '.join(what)}. "
                 f"Highest P(yes) {peak:.2f}. [strip](failures/{dest.name})")
    L.append("")
    # appendix
    L.append("## Appendix: look-by-look accuracy")
    L.append("Individual looks, `unclear` looks left out. *Yes looks found*: looks inside a labelled 'yes' period "
             "that reached the cut-off. *No looks right*: looks outside any 'yes' period that stayed below it.")
    L.append("")
    for key, title in (("yes_looks", "Yes looks found"), ("no_looks", "No looks right")):
        L.append(f"**{title}**")
        L.append("")
        L.append("| Question | " + " | ".join(_label(s, sids[s]) for s in order) + " |")
        L.append("|---|" + "---|" * len(order))
        for q in qs:
            L.append(f"| `{q}` | " + " | ".join(_agg(by[(sid, q)])[key] if by.get((sid, q)) else ""
                                               for sid in order) + " |")
        L.append("")
    dest = REPORTS / "part1.md"
    REPORTS.mkdir(exist_ok=True)
    dest.write_text("\n".join(L) + "\n")
    with open(REPORTS / "part1_clips.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["setting", "clip_id", "question_id", "truth", "answer", "right", "yes_periods", "caught",
                    "false_events", "start_errors_s", "evidence_in_yes", "evidence_scored", "looks_right",
                    "looks_scored", "yes_looks_hit", "yes_looks", "calls", "cost_usd", "model_seconds", "events"])
        for c in scores:
            w.writerow([c.setting, c.clip, c.question, int(c.truth), int(c.answer), int(c.right), c.yes_intervals,
                        c.caught, c.false_events, ";".join(f"{e:+.2f}" for e in c.start_errors), c.evidence_in,
                        c.evidence_scored, c.looks_right, c.looks_scored, c.yes_looks_hit, c.yes_looks, c.calls, round(c.cost_usd, 6),
                        round(c.seconds, 2), ";".join(f"{e['start_s']:g}-{e['end_s']:g}" for e in c.events)])
    return dest


def main() -> int:
    rows, scores = collect()
    dest = write_report(rows, scores)
    print(f"wrote {dest.relative_to(ROOT)} and reports/part1_clips.csv ({len(scores)} clip results)")
    return 0
