# Next steps

What is done, and what could come next.

## Done

- **One command:** `run_all.py` records, finds the flash, detects, fuses and scores. `--from` restarts at a step.
- **Old results kept:** a rerun moves them to `<session>_old_<date>_<time>`. `--overwrite` replaces them.
- **Faster detection:** 4 cameras at once, batches of 16, only from the flash on. About 70 s to 22 s for a 1 min run.
- **Laps:** a lap column, a folder per lap, all laps side by side.
- **Live:** lap maps while the car drives, saved in `live/` of the session.
- **App:** Gradio app to record, run, watch live and see the results.
- **Tile map:** names of the floor mats, the calibration boards and the track, in `docs/calibration/tile_map*.pdf`.
- **Tiles in the code:** `tile_at(x, y)` gives the floor tile of a position. Every tape touch is numbered on the pictures and says its tile in `events.csv`, and the tiles are drawn faintly behind every result picture.
- **Docs:** every part has its own doc, plus the app and live, the physical track and a README written like a short paper.

## 1. Safer runs

- **Checkpoints:** write to a temporary file and rename it when complete, so a stopped step leaves no half file.
- **Frame cuts named by their settings:** for example `training/fps3/`, so cuts with another `--fps` never mix.

## 2. Storage and sync

- One shared place for all sessions, for example **Cloudflare R2** with `rclone` (10 GB free).
- Always upload the result files, the big videos only when needed.

## 3. The physical track

- Tile names, boards and track: done (`docs/calibration/tile_map*.pdf`).
- Still to do: a "start here" mark 30 cm before the start line, assembly steps, a photo from above.

This matters: if the track moves a few cm, the calibration no longer fits.

## 4. Docs

- A setup page for a new lab, with its own cameras and track.
- A list of known problems and their fixes.

## 5. Checks per run

- A short warning report after each run: a camera with few detections, a big spread, many unknown rows.
- Save the configs and the git commit in the run folder, so old results can always be explained.
- A camera health check before recording, and a pre demo check (cameras, GPU, power mode).

## 6. Better detection

- Retrain YOLO with frames where it went wrong. Fusion already knows them: a camera that was outvoted, a camera that saw nothing, a low confidence.

## 7. Proving the system is reliable

| Test | What it proves |
|---|---|
| Car on the measured floor points p1 to p13 | Accuracy in cm, the main number |
| Camera spread, already in every row | The cameras agree, about 6 cm |
| A person writes down every tape touch, compare with `events.csv` | How many touches the system finds or invents |
| A second flash at the end of a run | The sync stays right for the whole run |

The first and the third come first.

## 8. Reinforcement learning

The lab's autonomous RC cars run a model trained in a simulator (SAC in DonkeySim). Nothing measures how it drives on the real track. TAPE can.

- **Score real runs:** penalty per lap, tape touches, lap times and the path.
- **Synced logs:** our positions and penalties joined with the car's steering and throttle (`log.csv`, written with `POLICY_DEBUG` on) by Unix time. Needs the same clock (NTP) or a steering twitch the cameras see.
- **Episodes:** one CSV per lap or crash with state, reward and a done flag, made after the run.
- **Later:** a live stop signal, more than one car.

## 9. Useful beyond RL

- Driver scores and a leaderboard.
- An automatic referee for races.
- A dataset of runs with positions and penalties.

## Suggested order

1. Reliability tests (7)
2. RL episode files (8)
3. Checks per run (5), storage (2), safer runs (1)
