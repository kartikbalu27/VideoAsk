# Part 2 results: can Jev tell whether it's the same person?

Rebuilt by `reid evaluate` from the committed track files, labels and cached Jev answers, with no model calls. Clips: the three easy ones (`e1`–`e3`, two people dressed very differently in each); the other eight planned clips are deferred (no Flow credits). These are exploratory results on 3 reappearances: direction, not proof.

## 1. Easy-case gate (Step 2): **FAIL**, so the experiment stopped here

Jev was shown two cut-outs side by side and asked: "The left picture and the right picture each show one person. Is it the same person in both pictures?" 130 pairs: views of the person before they disappeared against views after they came back ("same"), and the other person at the same moments against the same "after" views ("different"). Full report: [`part2_gate.md`](part2_gate.md).

| Clip | What happens | Same person: right at 0.5 | P(same), same person | Different people: right at 0.5 | P(same), different people |
|---|---|---|---|---|---|
| `e1_behind_stack` | walks behind a stack | 9/20 | 0.08–0.81 | 20/20 | 0.04–0.07 |
| `e2_crossing` | hidden by the other person passing | 25/25 | 0.84–0.90 | 25/25 | 0.04–0.13 |
| `e3_leave_return` | leaves the frame, comes back facing the other way | 1/20 | 0.11–0.58 | 20/20 | 0.03–0.09 |

- **No mix-ups:** every "different" pair scored 0.13 or below.
- **Every failure is a missed match:** 30 of 65 "same" pairs scored below 0.5. Jev recognised the woman in `e2`, seen side-on before and after, every time, but not the man in `e3`, seen from behind as he left and from the front carrying a box when he came back, nor (about half the time) the man in `e1` when he was partly hidden by the stack.
- **No cut-off would have passed:** the lowest "same" score (0.08) is below the highest "different" score (0.13).
- **So Jev wasn't run as a re-joining method,** and experiments B (whole frame), C (more pictures) and E (cut-off) weren't run. Whether a whole frame or several pictures would have rescued Jev is untested.

## 2. The free methods on the 3 reappearances

Every method re-joins the same ByteTrack pieces (one detector: YOLO11n-pose, 1280 px, confidence 0.25). BoT-SORT runs as its own tracker on the same detector and is matched to the pieces by box overlap (IoU ≥ 0.5). Outcomes: ✅ correct re-join, ❌ mix-up (joined to the wrong person), ⚠️ missed (treated as a new person).

| Clip | Event | Gap | Plain ByteTrack (floor) | Week 4 stitching, as delivered (2 s) | Week 4 stitching, any gap | BoT-SORT + re-ID (defaults) | BoT-SORT + re-ID (30 s buffer) |
|---|---|---|---|---|---|---|---|
| `e1_behind_stack` | behind (reappearance) | 2.04 s | ⚠️ missed | ⚠️ missed | ⚠️ missed | ⚠️ missed | ⚠️ missed |
| `e2_crossing` | passing (reappearance) | 0.21 s | ⚠️ missed | ✅ correct | ✅ correct | ✅ correct | ✅ correct |
| `e3_leave_return` | returns (reappearance) | 3.25 s | ⚠️ missed | ⚠️ missed | ✅ correct | ⚠️ missed | ⚠️ missed |
| **Total** | | | 0 right, 0 mix-ups, 3 missed | 1 right, 0 mix-ups, 2 missed | 2 right, 0 mix-ups, 1 missed | 1 right, 0 mix-ups, 2 missed | 1 right, 0 mix-ups, 2 missed |

- **Week 4's stitching** re-joins only someone who reappears within 2 s and 0.75 standing heights of where they were lost. With any gap allowed, distance still decides.
- **BoT-SORT** kept the woman's ID through the crossing in `e2`, which ByteTrack lost. It missed `e1` and `e3`, and the 30 s buffer changed nothing: its output was identical to the defaults. In Ultralytics' BoT-SORT, appearance is compared only for a lost person whose *predicted* box still overlaps the new detection (IoU ≥ 0.5, `proximity_thresh`). After a 2–3 s disappearance, the motion prediction has drifted away from where the person reappears, so their appearance is never consulted, however long they're kept. Its re-ID features also come from the detector, not a dedicated re-ID model (gap 54).
- 3 reappearances with clearly different clothes are far too few to rank these methods; they show whether each method handles each kind of disappearance at all.

## 3. Not tested (deferred until there are Flow credits)

- **Look-alikes** (`l1`–`l5`: same uniform, one small difference). The case that matters most for mix-ups.
- **Gaps of about 5 s** (`g1`, `g2`, experiment D).
- **A fall behind boxes with three people** (`f1`).
- **How published and sports trackers handle reappearances,** and the experiments that would come from it.

Prompts for all of these are in `docs/CLIP_PLAN_PART2.md`. Since Jev already fails the easy cases, they matter mainly for comparing the free methods, or for testing a different model or view later.

