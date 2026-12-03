# video-ask

Ask any video a plain yes/no question, such as *"Has anyone fallen and is now on the ground?"*. The tool tells you:

- **whether** it happened
- **when** it happened (start and end of each event)
- **how sure** the model is (peak and mean score, and how many looks agreed)
- **which frames** show it, saved as captioned images

It works on any video and any question with no code changes. It uses **Jev** by default and can switch to **Gemma** with one flag.

Results on our test clips are in [`reports/part1.md`](reports/part1.md), and Part 2 (can Jev tell whether it's the same person?) is in [`reports/part2.md`](reports/part2.md). What worked and what didn't is in [`docs/SUMMARY.md`](docs/SUMMARY.md), and known limits are in [`docs/GAPS.md`](docs/GAPS.md).

## Install

You need Python 3.12 or later, and `ffmpeg` on your PATH (`brew install ffmpeg` on a Mac).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

`pyproject.toml` pins the direct dependencies. `requirements.lock` lists the exact environment the results were produced with, including the `[crop]` extras below.

Put the API keys in a file called `.env` in this folder. It's git-ignored; never commit it.

```
TYPESAFE_API_KEY=...   # Jev
GEMINI_API_KEY=...     # Gemma (only if you use --model gemma)
```

**Optional, only for `--crop person`:** run `pip install -e '.[crop]'`, then copy the person detector weights `yolo11n-pose.pt` (from Week 4) into `models/`.

## Use

```bash
video-ask --video clip.mp4 --question "Is anyone not wearing a high-visibility vest?"
```

It prints one line, for example:

```
YES (Jev): 1 event at 2-9.5 s (peak 0.99, mean 0.98, 16 looks)
```

| Option | Default | What it does |
|---|---|---|
| `--video` | (required) | Any video file `ffmpeg` can read (mp4, mov, avi, …). |
| `--question` | (required) | Any yes/no question. It's sent to the model unchanged. |
| `--out` | `out/<video name>` | Where the results go. |
| `--model` | `jev` | `jev` or `gemma`. Nothing else changes when you switch. |
| `--every` | `0.5` | Seconds between looks. |
| `--frames` | `1` | `1`, `2` or `4` frames shown at once, tiled in time order. |
| `--crop` | `none` | `person`: ask about each person separately, cut out of the frame. |
| `--cutoff` | `0.7` | A look counts as "yes" when the model's score is at least this. |
| `--max-gap` | `1` | How many "no" looks an event may contain before it's split. |
| `--max-requests` | `300` | The most new model calls one run may make. |
| `--dry-run` | | Shows how many calls the run would make and what they'd cost, without calling anything. |

**Writing questions.** Each look is a single still frame, so ask about something you can *see* in one frame. "Is anyone lying on the floor after a fall?" works. "Did anyone trip?" asks about something that happened between frames, so it doesn't.

**Cost.** With Jev, a 10 s clip at the defaults is 20 calls, about $0.0007. Gemma is on the free tier, so it costs nothing but takes about 7 s per call. Google may use free-tier inputs, so **don't send customer footage to Gemma.**

## What it writes

| File | Contents |
|---|---|
| `result.json` | The answer (`yes`, `no` or `incomplete`); every event with its start, end, peak and mean score and number of looks; the settings; the exact prompt; the cost. |
| `timeline.csv` | One row per look: time, P(yes), whether it was a "yes", which event it belongs to, cost, and any error. |
| `evidence/` | The image the model saw for every "yes" look, captioned with its time and score, plus `strip.jpg` showing all of them at once. |
| `frames/`, `looks/` | Every frame taken from the video, plus the tiled images (with `--frames 2` or `4`) or the person crops (with `--crop person`). |

**P(yes) is the model's own score, not a calibrated probability.** For example, 0.9 doesn't mean "right 90% of the time".

An answer of `incomplete` means some calls failed and nothing reached the cut-off. Run the same command again: only the failed calls are retried.

## How it works

1. **Look:** it takes the frame every `--every` seconds and resizes it to 512×384.
2. **Ask:** it sends each look to the model with the question and gets back P(yes).
   - Jev returns P(yes) directly.
   - Gemma answers in JSON, which is converted to P(yes).
   - The prompt wording for each model is in [`configs/prompts.yaml`](configs/prompts.yaml).
3. **Decide:** looks with P(yes) at or above `--cutoff` are "yes". A run of "yes" looks is one event, allowing `--max-gap` "no" looks inside it.
4. **Save:** it writes the files above.

Every answer is cached in `runs/answer_cache.jsonl`, keyed by the model, the exact image and the exact prompt. Rerunning anything is therefore free and gives identical results.

## Reproducing the Part 1 results

The test clips are git-ignored and shared separately. Put each one at `data/<clip_id>/clip.mp4`, as listed in `data/clips.csv`, and then run:

```bash
video-ask check-labels          # checks every data/<clip>/labels.csv
video-ask experiment all        # runs every experiment in configs/experiments.yaml; cached answers aren't re-sent
video-ask evaluate              # rebuilds reports/part1.md from the cache, with no model calls
pytest -q                       # unit tests, with fake models and no API calls
```

To add a test question, add it to [`configs/questions.yaml`](configs/questions.yaml), list it against its clips in `data/clips.csv`, and label the clips in `data/<clip_id>/labels.csv`. To add an experiment, add an entry to [`configs/experiments.yaml`](configs/experiments.yaml) that changes one setting from the baseline.

## Part 2: re-identifying a person (`reid`)

Part 2 asked whether Jev can tell if someone who reappears is the same person seen before. It compared Jev with Week 4's stitching and with BoT-SORT. The code is in `src/reid/` and the settings are in [`configs/reid.yaml`](configs/reid.yaml). It needs the `[crop]` extras and the detector weights in `models/`, as for `--crop person`.

The clips are git-ignored. Put each Flow clip at `~/Documents/Fortune AI Docs/Week 5/Clips/Part 2/<clip_id>.mp4`, as listed in `data/reid/clips.csv`, and then run:

```bash
reid import          # copy the clips into data/reid/<clip>/clip.mp4
reid track           # detector + ByteTrack, BoT-SORT and BoT-SORT (30 s buffer); writes the committed track files
reid sheets          # contact sheets with track IDs, for labelling data/reid/<clip>/people.csv
reid check-labels    # checks every people.csv against its track pieces
reid gate            # the easy-case gate: Jev on same/different pairs (cached) -> reports/part2_gate.md
reid evaluate        # rebuilds reports/part2.md from the tracks, labels and cache, with no model calls
```

`reid gate --dry-run` counts the Jev calls a run would make without calling anything. The track files, labels and gate answers (`reports/part2_gate.csv`) are committed, so `reid evaluate` works without the clips. `reid gate` needs the clips, because it redraws the pictures, but every answer comes from the cache, so a re-run costs nothing.

