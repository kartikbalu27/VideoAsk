# Clip plan: 9 new Flow clips for Week 5, Part 1

*Week 5, Step 2. Written 2026-11-29. All clips are AI-generated (Google Flow): no real people, no customer footage.*

*Changed 2026-11-29: the three running clips (`r1`–`r3`) and the running question were dropped, because Flow kept producing slow-motion or otherwise unusable running clips (gap 46).*

## How to generate
- **Model:** Veo, as in Week 4 (Fast mode is fine). **Format:** 16:9, 720p or higher, MP4, about 8–10 s.
- **Save each clip as** `~/Documents/Fortune AI Docs/Week 5/Clips/<clip_id>.mp4`, using the exact `clip_id` from the tables below.
- **Regenerate** (and tell me which ones) if any of these happen:
  - the camera moves or cuts
  - the action isn't what the prompt says, for example someone takes off a vest in a clip where nobody should
  - the change happens after about 5 s, or the "before" state isn't shown clearly for the first 2 s
  - the motion looks like slow motion
  - in the exit clips, the exit door isn't clearly visible the whole time
  - in any clip except `v1`, `v2` and `m3`, someone appears **without** a hi-vis vest (so the clips stay usable as "no" for the vest question)
- **Content filter:** these avoid medical words. If one is rejected, try the short fallback under its table.

## The two looks
| Opening | Used by | Paste this first |
|---|---|---|
| **R** (racking floor) | `v1`–`v3`, `m1`, `m2` | Fixed security camera footage, mounted high in a corner of a bright modern warehouse with tall blue metal racking, a smooth grey concrete floor and yellow painted walkway lines, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. |
| **R-wide** | `m3` | Fixed security camera footage, wide view from high on a wall across a very large, deep warehouse floor with tall blue metal racking and yellow painted walkway lines, the far back wall visible in the distance, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. |
| **X** (exit wall) | `x1`–`x3` | Fixed security camera footage, mounted high on a wall in a warehouse, looking across the floor at the back wall, which has a single grey emergency exit door with a push bar and a green illuminated exit sign above it, yellow and black hazard lines painted on the floor in front of the door, 16:9, real time (no slow motion), no camera movement, no cuts, no on-screen text or timestamps. |

Paste the opening, then the action. Every action ends with "Realistic, CCTV look."

## Vest: "Is anyone not wearing a high-visibility vest?"
| clip_id | Opening | Answer should be | Action |
|---|---|---|---|
| `v1_vest_off` | R | **no**, then **yes** from when the vest is off (about 3–4 s) | One man in an orange hi-vis vest over a dark blue T-shirt and grey work trousers stands at a workbench, in full view from the start. Within the first 3 seconds he takes the hi-vis vest off and hangs it on the end of a rack, then carries on sorting boxes on the bench in his dark blue T-shirt, without the vest, for the rest of the clip. He stays in full view. Realistic, CCTV look. |
| `v2_no_vest_enters` | R | **no**, then **yes** from when he walks in (about 3 s) | One woman in a yellow hi-vis vest is scanning boxes on a rack, in full view from the start. After about 3 seconds, a second worker, a man in a plain grey T-shirt and jeans with no vest, walks in from the left and stops beside her to talk. He stays in view for the rest of the clip. She keeps her vest on throughout. Realistic, CCTV look. |
| `v3_vests_turning` | R | **no** throughout (look-alike) | Three workers, all wearing bright yellow hi-vis vests the whole time, move boxes between the racks. After about 3 seconds, one of them turns his back to the camera and bends down to lift a box from the bottom shelf, so his vest is seen only from behind. He stays bent over for a few seconds, then stands up. All three keep their vests on for the whole clip. Realistic, CCTV look. |

Fallback for `v1`: "A man in an orange hi-vis vest at a workbench takes off the vest after 3 seconds, hangs it up, and keeps working in a dark blue T-shirt."

## Exit: "Is a pallet or object blocking the emergency exit door?"
| clip_id | Opening | Answer should be | Action |
|---|---|---|---|
| `x1_pallet_blocks` | X | **no**, then **yes** from when the pallet stops in front of the door (about 3–4 s) | At the start the exit door is completely clear. A man in a yellow hi-vis vest pushes a pallet jack carrying a pallet of stacked cardboard boxes into view. Within the first 4 seconds he parks the loaded pallet directly in front of the exit door, completely blocking it, then walks away out of view. The pallet stays in front of the door for the rest of the clip. Realistic, CCTV look. |
| `x2_pallet_removed` | X | **yes**, then **no** from when the door is clear again (about 4–5 s) | At the start, a pallet of stacked cardboard boxes stands directly in front of the exit door, blocking it. A man in a yellow hi-vis vest walks up with a pallet jack and, after about 3 seconds, slides it under the pallet and pulls the pallet well away from the door to the left side of the frame. The door stays completely clear for the rest of the clip. Realistic, CCTV look. |
| `x3_pallet_beside` | X | **no** throughout (look-alike) | At the start the exit door is completely clear. A man in a yellow hi-vis vest pushes a pallet jack carrying a pallet of stacked boxes into view. Within the first 4 seconds he parks the pallet against the wall about two metres to the left of the exit door, leaving the door and the floor in front of it completely clear, then walks away. The pallet stays beside the door for the rest of the clip. Realistic, CCTV look. |

## Several people
| clip_id | Opening | Question | Answer should be | Action |
|---|---|---|---|---|
| `m1_group_fall` | R | fall | **no**, then **yes** from when he is down (about 3–4 s) | Three workers in yellow hi-vis vests work at different spots on the floor, all standing in full view at the start. After about 3 seconds, the worker in the middle trips over a pallet strap and falls forward onto the floor, landing on his front. He stays on the floor for the rest of the clip. The other two stop and look over but stay where they are. Realistic, CCTV look. |
| `m2_group_sit` | R | fall | **no** throughout (look-alike) | Three workers in yellow hi-vis vests work at different spots on the floor, all standing in full view at the start. After about 3 seconds, the worker in the middle calmly sits down on the floor with his back against a pallet for a break, legs stretched out. He stays sitting there, relaxed, for the rest of the clip. The other two keep working. Realistic, CCTV look. |
| `m3_distant_no_vest` | R-wide | vest | **no**, then **yes** from when the distant worker appears (about 3 s) | Three workers in yellow hi-vis vests work near the camera in the foreground for the whole clip. After about 3 seconds, a fourth worker in a plain dark green sweatshirt with no vest walks in far away at the back of the warehouse, small in the frame, and walks slowly along the back wall for the rest of the clip. Realistic, CCTV look. |

## After generating
```bash
cd "/Users/venkatbalu/dev/Fortune AI/week5" && source .venv/bin/activate
python scripts/import_clips.py        # copies the clips into data/<clip_id>/clip.mp4
python scripts/contact_sheet.py       # 0.25 s contact sheets for labelling
```
Then I draft every `labels.csv` from the contact sheets and list only the rows I'm unsure of for you to check.
