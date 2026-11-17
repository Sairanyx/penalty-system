# Pipeline, app and calibration

In this order. 1 to 3 this week. 4 and 5 if there is time, 6 and 7 next week.

## 1. One command

- One script runs the whole pipeline: record, flash, detect, metres, fuse, plot, penalties.
- Progress bars with `tqdm`, and a clear line per step: `[3/6] Detect ... done 70 s`.
- Each step still works on its own.

## 2. Faster and safer

- Detection: threads first, then ffmpeg reading, smaller frames, one model with batches. About 70 s to 23 s for a 1 min run. See `docs/next_steps.md`.
- No overwriting: a new run gets a new name unless `--overwrite`.
- Checkpoints: write to a temporary file, rename when complete.

## 3. Gradio app

- Name and start a session, buttons for every step.
- See the pictures appear when ready.
- List all sessions.
- Download the pictures, CSVs and score.

## 4. Configs and folders

- All folders from `config.py`, no paths written in scripts.
- `floor_points.yaml` and `markers.yaml` into `configs/calibration/`.

## 5. Calibration

- Friendlier, simpler calibration code.
- Test for pixels to metres.
- Calibration docs, tidy image names.
- Plan for permanent floor markers.

## 6. Physical track doc

- Number every mat, ID under it and a small ID and arrow on top.
- Draw the layout with the mat IDs, the origin and the x and y directions.
- Mark where the track sits on the floor, so it can be rebuilt in the same place.
- Assembly steps and a photo from above.
- All in `docs/tracks/track2/TRACK2.md`, the template is there.

## 7. Live map

A map that redraws every second while the car drives, results about 5 s behind.

```
4 cameras ─► 4 reader threads ─► YOLO (batches) ─► pixels to metres ─► queue
                                                                         │
             live map, redrawn every 1 s  ◄─ penalties ◄─ fusion (waits ~5 s for all cameras)
```

- First a "fake live" that reads a recorded video at real speed, so it can be built without the lab.
- Then switch the readers to the live camera streams.
- Show it as a tab in the Gradio app: track, dots green to red, current lap, score so far.
- Needs the faster detection from 2.

## Done when

- one command runs the whole pipeline with progress
- detection faster, nothing overwritten
- the app shows and downloads results
