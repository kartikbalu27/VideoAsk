# Clip plan: 11 Flow clips for Week 5, Part 2 (re-identifying people)

*Week 5, Part 2, Step 1. Written 2026-12-01; prompts written out in full on 2026-12-02. All clips are AI-generated (Google Flow): no real people, no customer footage.*

> **Status (2026-12-03):** only `e1`–`e3` have been generated; Flow credits ran out. The other 8 clips are deferred until there are credits, so Part 2 runs on the three easy clips only (`data/reid/clips.csv`). The Part 1 clips aren't used: nobody in them disappears and comes back.

Each clip has 2–3 people, and at least one of them disappears and then reappears: behind something, after passing someone, or after leaving the frame.

## How to generate
- **Model:** Veo, as in Part 1 (Fast mode is fine).
- **Format:** 16:9, 720p or higher, MP4, 8 s.
- **Save each clip as** `~/Documents/Fortune AI Docs/Week 5/Clips/Part 2/<clip_id>.mp4`, using the exact `clip_id` in each heading.
- **Each prompt below is complete.** Copy the whole block into Flow.

**Regenerate** (and tell me which ones) if any of these happen:
- the camera moves or cuts, or the motion looks like slow motion
- **a person's clothes, hair, hat or build changes** during the clip, especially after they've been hidden. This is the one that matters most: if Flow changes someone, we can't know who they "really" are.
- someone appears or vanishes **in open view**, rather than behind the stack or at the edge of the frame
- the disappearance doesn't happen, for example the person walks around the stack in view instead of behind it
- an extra person appears who isn't in the prompt

## Easy: people who look very different

### `e1_behind_stack`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking along both side walls, a smooth grey concrete floor and yellow painted walkway lines. In the middle of the floor stands a large stack of cardboard boxes on pallets, about two metres tall and four metres wide, which completely hides anyone walking behind it. 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two people. A man in a red hoodie and blue jeans walks slowly from the left side of the frame toward the stack of boxes. A woman in a bright orange jacket with a blonde ponytail stands working at the racking on the right side the whole time, in full view. At about 2 seconds the man walks behind the stack and is completely hidden for about 2 seconds, then comes out from behind its right side and keeps walking right, staying in view until the end. Realistic, CCTV look.
```

### `e2_crossing`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two people walk toward each other along the main aisle at a normal pace, both in full view from the start: a man in dark blue overalls and a grey beanie coming from the left, and a woman in a bright orange jacket with a blonde ponytail coming from the right. At about 3 to 4 seconds they pass each other in the middle of the frame, the man walking directly in front of the woman so that he hides her for a moment, and both keep walking to the opposite side. Realistic, CCTV look.
```

### `e3_leave_return`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two people. A man in a green jacket and black trousers walks out of the frame on the right at about 2 seconds. A woman in a red top and blue jeans stays at the racking in full view the whole time, scanning boxes. At about 5 seconds the man in the green jacket walks back into the frame from the right, carrying a cardboard box, and stays in view until the end. Realistic, CCTV look.
```

## Look-alike: same uniform, one small difference

### `l1_behind_stack`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking along both side walls, a smooth grey concrete floor and yellow painted walkway lines. In the middle of the floor stands a large stack of cardboard boxes on pallets, about two metres tall and four metres wide, which completely hides anyone walking behind it. 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two workers who look alike: both wear a bright yellow hi-vis vest over a grey long-sleeved top, dark grey work trousers, black boots and a white hard hat, and are of similar height and build. Worker A has a short dark beard; worker B is clean-shaven. B stands working at the racking just to the right of the stack the whole time, in full view. A walks from the left toward the stack, and at about 2 seconds walks behind it, completely hidden for about 2 seconds, then comes out from behind its right side, passes close to B, and keeps walking right. Realistic, CCTV look.
```

### `l2_crossing`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two workers who look alike: both wear a bright yellow hi-vis vest over a grey long-sleeved top, dark grey work trousers, black boots and a white hard hat, and are of similar height and build. They walk toward each other along the main aisle, both in full view from the start. The one coming from the left has a red tool pouch on his belt; the other has none. At about 3 to 4 seconds they pass in the middle of the frame, the one with the pouch walking directly in front of the other and hiding him for a moment, and both keep walking to the opposite side. Realistic, CCTV look.
```

### `l3_leave_return`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two workers who look alike: both wear a bright yellow hi-vis vest over a grey long-sleeved top, dark grey work trousers, black boots and a white hard hat, and are of similar height and build. Worker A has a short dark beard; worker B is clean-shaven. A walks out of the frame on the right at about 2 seconds. B stays at the racking in full view the whole time. At about 5 seconds A walks back into the frame from the right and stays in view until the end. Realistic, CCTV look.
```

### `l4_newcomer`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking along both side walls, a smooth grey concrete floor and yellow painted walkway lines. In the middle of the floor stands a large stack of cardboard boxes on pallets, about two metres tall and four metres wide, which completely hides anyone walking behind it. 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Workers who look alike: each wears a bright yellow hi-vis vest over a grey long-sleeved top, dark grey work trousers, black boots and a white hard hat, and all are of similar height and build. At the start there are two of them. Worker A has a short dark beard; worker B is clean-shaven and stands working at the racking on the right the whole time. At about 1.5 seconds A walks behind the stack and stays hidden. At about 3 seconds a third look-alike worker, C, carrying a clipboard, walks into the frame from the left and stops in the open in front of the stack. At about 5.5 seconds A comes out from behind the right side of the stack. All three stay in view until the end. Realistic, CCTV look.
```

### `l5_both_behind`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking along both side walls, a smooth grey concrete floor and yellow painted walkway lines. In the middle of the floor stands a large stack of cardboard boxes on pallets, about two metres tall and four metres wide, which completely hides anyone walking behind it. 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two workers who look alike: both wear a bright yellow hi-vis vest over a grey long-sleeved top, dark grey work trousers, black boots and a white hard hat, and are of similar height and build. Worker A has a short dark beard; worker B is clean-shaven. At the start, A is on the left of the stack and B on the right, both in full view and walking toward it. At about 2 seconds both walk behind the stack at the same time and are hidden for about 2 seconds. Then each comes out on the opposite side from where they went in, A on the right and B on the left, and they keep walking away from the stack. Realistic, CCTV look.
```

## Long gap: out of view for about 5 seconds

### `g1_long_easy`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two people. A man in a red hoodie and blue jeans walks out of the frame on the left at about 1.5 seconds. A woman in a bright orange jacket with a blonde ponytail stays at the racking in full view the whole time. At about 6.5 seconds the man in the red hoodie walks back into the frame from the left and stays in view until the end. Realistic, CCTV look.
```

### `g2_long_lookalike`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Two workers who look alike: both wear a bright yellow hi-vis vest over a grey long-sleeved top, dark grey work trousers, black boots and a white hard hat, and are of similar height and build. Worker A has a short dark beard; worker B is clean-shaven. A walks out of the frame on the left at about 1.5 seconds. B stays at the racking in full view the whole time. At about 6.5 seconds A walks back into the frame from the left and stays in view until the end. Realistic, CCTV look.
```

## Fall: the Week 4 problem with several people

### `f1_fall_behind`
```
Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines. Across the middle of the floor runs a long, waist-high row of cardboard boxes. 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. Three workers in yellow hi-vis vests, all standing in full view at the start. Two wear white hard hats; the third wears a red hard hat. At about 2.5 seconds the worker in the red hard hat, walking beside the waist-high row of boxes, trips over a pallet strap and falls behind the row of boxes, out of sight. About 2 seconds later he gets up again and stands, then walks on. The other two stop and look over but stay where they are. Realistic, CCTV look.
```

## Fallbacks
If a prompt is rejected or Flow ignores the timing, keep the same opening (everything up to "no on-screen text or timestamps.") and replace the rest with one of these:
- **Behind the stack:** "Two warehouse workers; one walks behind the large stack of boxes in the middle of the floor, is hidden for two seconds, and comes out the other side. Realistic, CCTV look."
- **Leaving and coming back:** "Two warehouse workers; one walks out of the frame on the right and comes back three seconds later. Realistic, CCTV look."

## After generating
```bash
cd week5 && source .venv/bin/activate
reid import          # copies the clips into data/reid/<clip_id>/clip.mp4
reid track           # detector + ByteTrack, BoT-SORT and BoT-SORT (long) on every clip, about 45 s per clip
reid sheets          # contact sheets with ByteTrack IDs, for labelling
```
Then I draft every `people.csv` from the contact sheets, and list only the rows I'm unsure of for you to check.
