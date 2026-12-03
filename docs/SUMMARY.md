# Week 5: what worked and what didn't

## Part 1: asking any video a plain question

**What was built.** `video-ask` takes any video and any yes/no question. It reports whether the thing happened, when, how sure the model is, and the frames that show it. Jev and Gemma are swapped with `--model`.

**How it was tested.** We used 22 AI-generated clips and three questions: fall (15 clips, 8 of them look-alikes), missing hi-vis vest (4) and pallet blocking the exit (3). Each experiment changed one setting from Week 4's best result: Jev, one frame every 0.5 s, cut-off 0.7. All numbers are in [`reports/part1.md`](../reports/part1.md).

**What worked**
- **Baseline Jev on people questions:**
  - vests 4/4, including a small, distant worker
  - every one of the 6 falls caught, with a median start 0.25 s before the labelled moment
  - about **$0.0007 per 10 s clip**
- **Looking every 1 s** instead of every 0.5 s halved the cost and lost nothing.
- **Gemma on the exit question:** 3/3 against Jev's 2/3. But it was about **100× slower**, was only run on 6 hard clips, and can't be used on customer footage.

**What didn't work**
- **Telling a deliberate lie-down or sit from a fall.** Both lie-downs were called falls under every setting and with both models. One still frame can't show how someone got to the floor.
- **Jev on the exit question:** one clip missed, another caught 2.75 s late.
- **Showing 2 or 4 frames at once:**
  - It found fewer "yes" looks for every question: falls 95% → 55–80%, vests 98% → 73–75%.
  - It cost 1.6–2.8× as much.
- **Cutting out the person:**
  - no gain on falls
  - worse on vests: a new false alarm, and the distant worker found only by luck
  - 1.4–2.2× the cost
- **Changing the cut-off:** no setting beat 0.7.

**Recommendation**
- **Defaults:** Jev, one frame per second (0.5 s where a quick alert matters), no crop, cut-off 0.7.
- **For questions about objects and scenes,** try a stronger model.
- **For falls,** test a short window of frames around the moment the person goes down.

## Part 2: can Jev tell whether it's the same person?

**The question.** When someone disappears (behind boxes, behind another person, out of the frame) and someone shows up, can Jev compare a picture from before with one from after and say whether it's the same person? This is compared with Week 4's time-and-position stitching and with BoT-SORT, a free tracker that also uses appearance. Results: [`reports/part2.md`](../reports/part2.md).

**What was tested.** Flow credits ran out after 3 easy clips. Each has two people dressed very differently, and one of them disappears once: behind a stack, behind the other person, or out of the frame for 3 s. First came the brief's easy-case check. Jev was shown 130 pairs of cut-outs: the same person before and after, or two different people.

**Result: Jev failed the easy cases, so we stopped there, as the brief says.**
- **It never mistook one person for another.** Every "different" pair scored 0.13 or below.
- **It often wouldn't say "same" when the view changed:**
  - It recognised the woman seen side-on before and after: 25/25.
  - It recognised the man partly hidden by the stack only 9 times in 20.
  - It recognised the man seen from behind as he left and from the front as he came back only once in 20, even though his green jacket was plain to see.
  - No cut-off separates the two groups, because the lowest "same" score (0.08) is below the highest "different" score (0.13).
- **As a re-joining method,** it would treat most returning people as newcomers. That isn't dangerous, but it's no better than the free methods.

**The free methods on the 3 reappearances.** None mixed people up.
- **Week 4's stitching:** re-joined 1 as delivered, and 2 when allowed any gap.
- **BoT-SORT:** re-joined 1. A longer memory didn't help, because it only compares appearance when the person reappears close to where its motion model expects them.

**Recommendation.** Don't use Jev, as asked here, to re-join people. If re-joining after a disappearance is needed, test BoT-SORT with a dedicated re-ID model on footage with look-alikes.

## How far to trust this
- **All clips are AI-generated.** The same clips were used to explore and to decide, so there's no held-out set.
- **The samples are small.** In Part 1, one clip moves a rate by 10–30 points. Part 2 rests on 3 reappearances.
- **What wasn't tested** (deferred until there are credits; prompts ready): look-alikes, 5 s gaps, other views for Jev (whole frame, more pictures), and published or sports tracking methods.

Known limits are in [`GAPS.md`](GAPS.md) (gaps 40–56).
