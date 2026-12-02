# Week 5: what worked and what didn't

## Part 1: asking any video a plain question

**What was built.** `video-ask` takes any video and any yes/no question. It reports whether the thing happened, when, how sure the model is, and the frames that show it. Nothing in the code is specific to a question, and Jev and Gemma are swapped with `--model`.

**How it was tested.** We used 22 clips (13 from Week 4, 9 new, all AI-generated) and three questions:

| Question | Clips | Of which look-alikes |
|---|---|---|
| fall | 15 | 8 sits, kneels and lie-downs |
| missing hi-vis vest | 4 | 1 |
| pallet blocking the exit | 3 | 1 |

Each experiment changed one setting from the baseline. The baseline is Week 4's best result: Jev, one frame every 0.5 s, cut-off 0.7. All numbers come from [`reports/part1.md`](../reports/part1.md).

### What worked
- **Baseline Jev on people questions.**
  - **Vests: 4/4.** That includes a small worker far down the aisle, among others wearing vests.
  - **Falls: all 6 caught.** The median start was 0.25 s before the labelled moment the person was down, and the evidence frames show the fall.
  - **Cost:** about **$0.0007 per 10 s clip**, at about 3 s of model time.
- **Looking less often.** Looking every 1 s instead of every 0.5 s halved the calls and lost nothing:
  - falls 13/15 (the baseline got 12/15), vests 4/4
  - timing within 0.25 s of the baseline
  - Every 2 s still caught everything, but falls were flagged about 1 s later.
  - Every 0.25 s doubled the cost for no gain.
- **Gemma on the exit question.** On the 3 exit clips, Gemma got all 3 right and found 70% of the "yes" looks, against Jev's 2/3 and 13%. But Gemma was about **100× slower** (200–300 s per clip on the free tier), and it was only run on 6 hard clips. It also can't be used on customer footage, because Google may use free-tier inputs.

### What didn't work
- **Telling a deliberate lie-down or sit from a fall.** The two lie-downs (`d2`, `ho3`) were called falls under every setting, with both models and with the person crop. The group sit (`m2`) was called a fall under most settings. In a single still frame, a person lying on the floor looks the same whether they fell or lay down.
- **The exit question with Jev.** One "yes" clip was missed (best score 0.26) and the other was caught 2.75 s late. Jev seems weak at "is this object in the way of that door". We didn't reword the question, so as not to tune it on the 3 test clips.
- **Showing 2 or 4 frames at once.** This found fewer of the "yes" looks for every question.
  - **Share of "yes" looks found:**

    | Question | 1 frame | 2 frames | 4 frames |
    |---|---|---|---|
    | fall | 95% | 55% | 80% |
    | vest | 98% | 75% | 73% |
    | exit | 13% | 0% | 0% |

  - 4 frames lost the distant worker with no vest.
  - It cost 1.6–2.8× as much.
  - Each frame kept its full size, so lost detail isn't the cause. The model probably reads a grid as a less clear picture.
  - Caveat: the running question, which needs motion, was dropped (gap 46). So this was never tested on a question where seeing motion should matter most.
- **Cutting out the person.** Each person found by a detector was cropped and asked about separately.
  - **Falls:** no change, the same 3 mistakes.
  - **Vests:** worse, 3/4. There was a new false alarm when a neighbouring worker's legs were at the edge of a crop. The distant worker was only caught 5 s late, and by luck: the detector never found them.
  - **Cost:** 1.4–2.2× as much.
- **Changing the cut-off.** 0.8 removed one false fall alarm but lost the exit catch. 0.5 and 0.6 changed nothing. We kept 0.7.

### Recommendation
- **Defaults:** Jev, one frame, no crop, cut-off 0.7.
  - Use **one look per second** where cost matters.
  - Use 0.5 s where a quick alert matters.
- **For questions about objects and scenes** (doors, pallets), try Gemma or another stronger model, on footage that's allowed to leave the company.
- **For falls,** the remaining mistakes are the lie-downs. Telling them apart needs what happened *before* the person was on the floor, not a better single frame. A short window around the moment the person goes down is the obvious next thing to test.

### How far to trust this
- 22 clips, nearly all AI-generated.
- The same clips were used to explore and to choose defaults, and there's no held-out set.
- One clip moves a rate by 10–30 points.
- Gemma was run on 6 hard clips only (gap 47).
- Labels were drafted by one person, who flagged the unclear ones for a second check (gap 44).

Treat these results as direction, not proof. Known limits are listed in [`GAPS.md`](GAPS.md) (gaps 40–50).

## Part 2: re-identifying a person

*To be added after Part 2.*
