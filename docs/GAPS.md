# List of Gaps: Week 5

*Week 5, `video-ask` (Part 1) and person re-identification (Part 2). Started 2026-11-28. Gaps 1–20 are in the Week 3 list and 21–39 in the Week 4 list (`Week 4/Deliverables/List of Gaps (Week 4).md`). This list continues from 40.*

40. **Jev accepts several images in one call, but the tool doesn't use that.**
    - The Step 0 probe sent two frames as two separate images in one Jev call, and it was accepted (P(yes) 0.85 for "did the person move", on frames 1.0 s and 4.0 s of `d4_fall_forward`).
    - The tool instead tiles 2 or 4 frames into one image, so Jev and Gemma are shown exactly the same thing.
    - Whether Jev does better with separate images than with one tiled image isn't tested.
41. **Videos with a variable frame rate may get slightly wrong look times.**
    - Frames are picked as frame number round(time × frame rate), as in Weeks 2–4. That is exact for constant-rate video, including every Flow clip.
    - Phone and some camera recordings change frame rate as they go. For those, the tool prints a warning and marks `variable_frame_rate` in `result.json`, but doesn't correct the times.
42. **With 2 or 4 frames, the first looks of a video repeat the first frame.**
    - Each tile shows the current frame and the looks before it. At the very start there are no earlier looks, so the first frame fills the empty tiles.
    - A model may read the repeated frames as "nothing is moving". This only affects the first 0.5–1.5 s of each video.
43. **The Gemma prompt now says "a camera" instead of "a warehouse camera".**
    - The tool is meant for any video, so the Week 2–3 prompt's "warehouse" was dropped. Otherwise the JSON prompt is unchanged.
    - Jev with one frame gets the question alone, exactly as in Week 4.
44. **Only the uncertain labels are checked by a person.**
    - I draft every label from 0.25 s contact sheets. The user checks only the rows I flag as uncertain, because most clips are clear-cut.
    - The `checked` column records who confirmed each row (`user` or `drafter`), so the report can say how many were checked by a person.
    - Confident rows have one labeller and no second check, so a mistake in a clear-looking clip could go unnoticed. As in Week 4 (gap 29), there's no agreement figure.
45. **Jev's scores vary slightly from one call to the next.**
    - Asking Jev again with the same 20 `d4_fall_forward` frames and the same question as Week 4 gave P(yes) within **0.01** of Week 4's on every look. Every look was on the same side of the 0.7 cut-off, and the event was identical (2.5–9.5 s).
    - So Jev isn't perfectly repeatable. The cache keeps the first answer, so reruns of our tool give identical numbers. A fresh call can still move a look that sits within about 0.01 of the cut-off.
46. **The running question was dropped, so no question really needs motion.**
    - The plan had a fourth question, "Is anyone running?", with three clips (walks then runs; one of two people runs; brisk walk as a look-alike). Flow kept producing unusable clips, mostly slow motion, even when told "no slow motion". So the question was dropped before any model saw it.
    - That leaves three questions: `fall`, `vest` and `exit`. The brief doesn't name which non-fall questions to test.
    - Running was the clearest test of whether showing 2 or 4 frames at once helps with motion (experiment C). Falls still partly test this (standing, then down), but a question that can't be answered from any single frame isn't tested.
    - Real or filmed footage of running would fill this gap. Generated video seems poor at realistic running speed.
47. **Gemma was run on only 6 clips, chosen after seeing Jev's results.**
    - To fit the time available, experiment D was cut from all 22 clips to 6: the three exit clips, `d2_lie_down`, `m2_group_sit` and `m3_distant_no_vest`. The brief only asks that switching models be easy, which Step 1 showed.
    - The six were picked *because* Jev struggled or was close on them. So D shows how Gemma does on hard cases, not how the two models compare overall.
    - Gemma's accuracy on the other 16 clips, and so on the falls and the easy vest clips, is untested.
48. **The person crop uses Week 4's detector, whose licence may not suit a product.**
    - Experiment F finds people with YOLO11n-pose (Ultralytics), the same model and pinned version as Week 4, using its person boxes only.
    - Ultralytics is AGPL-3.0. That's fine for this internship's experiments, but shipping it inside a closed product needs a paid Ultralytics licence or a permissively licensed detector instead, such as torchvision's Faster R-CNN (BSD) or RT-DETR (Apache-2.0).
    - The crop only needs person boxes, so the detector can be swapped without changing anything else.
49. **The person crop was run on `fall` and `vest` only.**
    - `exit` asks whether a pallet blocks a door. It isn't about a person, so cutting out the person can't answer it, and F skips it.
    - A general tool would need to choose, per question, whether a crop makes sense. The tool leaves that to the user (`--crop person` is off by default).
50. **The person crop can only ask about people the detector finds.**
    - A look where nobody is found scores 0 and is counted as "no". The report counts how many 'yes' looks this hits, so detector misses are visible, not hidden by a fallback to the whole frame.
    - In `m3_distant_no_vest`, the small worker with no vest at the back of the aisle (about 75 px tall in the 1280×720 video) is never found at the detector size chosen before the run (1280 px, confidence 0.25). In a one-frame check afterwards, running the detector at 1920 px found them with confidence 0.82. This wasn't adopted, because it was chosen after seeing this clip.
    - In the run, `m3` was still caught, but only at 9.0–9.5 s (5.25 s late): by then the distant worker had walked close enough to appear in the corner of a *nearby* worker's crop. So the catch was luck, not the crop working.
    - The report's count of 'yes' looks with nobody found (0 for both questions) can't see this, because the labels say whether *someone* is a yes, not *which* person. Scoring each person would need per-person labels.
    - Crops include parts of neighbouring people. In `v3_vests_turning` (everyone in vests), Jev said yes at 0.92–0.94 on crops of a worker bending over in a clearly visible vest, with another worker's legs at the crop's edge, vest out of view. That's a false alarm the whole frame didn't produce. Which of the two Jev was answering about can't be told from one score.
    - A look's score is the highest over its people, and each person is asked about separately. Questions about how people relate to each other or to the scene ("is anyone standing too close to the forklift?") lose that context.
    - The crop changes three things at once compared with a whole-frame look: the background is removed, the person is cut from the full-resolution frame (not the 512×384 resize), and the frame isn't squashed from 16:9 to 4:3. F measures their combined effect.
51. **Part 2 replays Week 4's stitching on new detections, not Week 4's own.**
    - Every Part 2 method (ByteTrack, Week 4 stitching, BoT-SORT and Jev) works from one detector run at 1280 px with confidence 0.25, so they differ only in how they re-join people. Week 4 ran the same model at 640 px.
    - At 1280 px, more small or partly hidden people are found, so tracks may break in different places than they would have in Week 4. The stitching rule and its numbers (2 s, 0.75 standing heights, confidence 0.3) are exactly as delivered; only its input boxes differ.
52. **Part 2 was tested on 3 easy clips only.**
    - Flow credits ran out after the three easy clips (`e1`–`e3`: two people dressed very differently, one disappears once). That's 3 reappearances, with gaps of 0.2, 2.0 and 3.25 s.
    - The eight other planned clips weren't made, so these weren't tested at all:
      - look-alikes (same uniform, one small difference), the case where mix-ups matter most
      - gaps of about 5 s
      - a fall behind boxes with three people
    - Their prompts are ready in `docs/CLIP_PLAN_PART2.md`.
    - The Part 1 clips with several people weren't used, because nobody in them disappears and comes back.
    - Since Jev failed the easy clips, the missing clips matter mainly for comparing the free methods, or for testing another model or view.
53. **The easy-case gate used clear views only, and its pairs are correlated.**
    - A view was skipped if its cut-out also held more than 25% of another person. This rule was added after looking at the pictures, before any result: in `e2` the two walk side by side from 2.5 to 4.6 s, so each one's cut-out was mostly the other person.
    - In real use, the last view before someone disappears is often the crowded or half-hidden one. So the gate was, if anything, easier than real re-joining, and Jev still failed it.
    - The 130 pairs come from 3 reappearances, with views 0.25 s apart, so they amount to 3 events, not 130 independent tests.
    - The pass rule's limit on "different" pairs at 0.7 or above was raised from 1 to 2 when the gate grew to about 150 pairs. That was before any result, and it made no difference: no "different" pair scored above 0.13.
54. **BoT-SORT was run as shipped, and its re-ID rarely gets a say.**
    - It ran with Ultralytics' defaults, plus a 30 s buffer variant. `model: auto` takes appearance features from the detector, not from a dedicated re-ID model trained to tell people apart.
    - Appearance is only compared for a lost person whose predicted box still overlaps the new detection (IoU ≥ 0.5, `proximity_thresh`). After a 2–3 s disappearance that's rarely true, so in `e1` and `e3` appearance was never consulted, and the 30 s buffer changed nothing.
    - A lower `proximity_thresh`, or a dedicated re-ID model, might let BoT-SORT re-join people by appearance. Neither was tried: BoT-SORT was the comparison, not the subject, and tuning it on 3 reappearances would mean little.
55. **Jev was tried with one view and one prompt only.**
    - The gate showed two cut-outs side by side with the plain question "Is it the same person in both pictures?". Jev failed it, so as the brief says, the experiment stopped there.
    - These weren't tested:
      - the whole frame with the person outlined (experiment B)
      - several pictures of the person from before (experiment C)
      - other cut-offs as a re-joining method (experiment E)
      - other wordings, such as asking about the clothes instead of "same person"
    - Jev wasn't run as a re-joining method, so the comparison with Week 4 and BoT-SORT covers the free methods only.
    - The failures were mostly a change of viewpoint (from behind, then from the front) or being half-hidden. That suggests more than one picture of the person (C) is the variant most likely to help.
56. **How published and sports trackers handle reappearances wasn't researched.**
    - The brief asks for this. It was deferred with the extra clips, because the ideas it would produce (best-view selection, banks of past views, joint assignment, direction of travel) need look-alike and multi-return clips to test.
    - With only 3 easy reappearances there was nothing to test them on.
