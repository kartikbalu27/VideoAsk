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
