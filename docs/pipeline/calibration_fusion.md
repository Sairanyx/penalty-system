# Calibration to fusion

What fusion gets from calibration, what it needs to do and why.

- **Fusion:** read this first, then `fusion_penalties.md` for exactly what you give to penalties.

Here's just a short pipeline idea, these are directories from the one drive folder. in data/processed/2026-10-13_s01_track2_centre/world are the cvs, the ones you can work with for now. So those csvs are the output from a processed video from calibration to fusion.

```
detections/camN.csv  ->  detections_to_world.py  ->  world/camN.csv + session.yaml  ->  fusion  ->  fused.csv
```

## Getting the data

Use the centre session `2026-10-13_s01_track2_centre`. It is on OneDrive. I sent the link by email last week.

You need these files, with the same folders as in the repo:

```
data/raw/2026-10-13_s01_track2_centre/session.yaml
data/processed/2026-10-13_s01_track2_centre/world/cam1.csv ... cam4.csv
```

Either copy them into `data/` in the repo, or put the path of the folder that holds `data/` in `.env` as `DATA_DIR`. The scripts look there.

## What you get

The data is on the shared drive, same folder names as here. There are real files already for `2026-10-13_s01_track2_centre`.

```
data/processed/<session>/world/cam1.csv ... cam4.csv   (car positions in metres)
data/raw/<session>/session.yaml                        (flash time per camera)
```

```
frame,time_ms,x_m,y_m,confidence
0,0.0,1.148,0.8214,0.919
1,18.0,1.1478,0.8213,0.919
```

| Column | What |
|---|---|
| `frame` | frame number in that camera's video |
| `time_ms` | time in that camera's video, its own clock |
| `x_m`, `y_m` | car position on the floor in metres, the same world coordinates for all cameras |
| `confidence` | model confidence 0 to 1 |

No row means that camera did not see the car in that frame.

`session.yaml` has the flash time per camera, for example:

```
flash_ms:
  cam1: 11716
  cam2: 12408
  cam3: 12182
  cam4: 12364
```

## Some info

- **The cameras started recording at different times.** The flash is at 11.7 s in cam1 and 12.4 s in cam2. So the same moment has a different `time_ms` in each camera.
- **The cameras skip frames.** Usually a frame every 39 ms, but sometimes a gap up to 1.9 s. So frame numbers can not be used for time, only `time_ms`.
- **The times never line up exactly.** cam1 can have a frame at 2000 ms and cam2 at 2013 ms.
- **The cameras agree well.** After syncing, two cameras put the car 3 to 5 cm apart (median). Part of this is the car moving between the two frames.

## What is already there

A working version of the whole fusion step is in the repo. It already made `fused.csv` for the centre session, so penalties can start now. It is there for you to read and follow. You make your own versions with the normal names, either by changing your code step by step to match it, or by writing them again yourself.

All files are on the branch `feat/fusion-session` (and on `development`).

### 1. `src/penalty_system/fusion/fuse_example_working.py`

Your `fuse_positions`, with the names changed to fit the pipeline. The logic is yours and did not change.

| Part | What it does |
|---|---|
| `CameraObservation` | one camera's position at one grid time: `camera`, `time_ms`, `x_m`, `y_m`, `confidence` |
| `FusedPosition` | one fused row: `time_ms`, `x_m`, `y_m`, `confidence`, `cameras`, `spread_m`, `status` |
| `fuse_positions(times, observations, outlier_threshold_m=0.10)` | for each time: takes the cameras there, leaves out an outlier, averages them |
| `_unknown(time_ms)` | the row for a time no camera saw, used twice instead of writing the same dict twice |
| `_majority_consensus` | your outlier check, not changed |

**Compare it with your `fuse.py`.** The differences are listed in "Changes to `fuse.py`" below. Make the same changes in your file.

### 2. `tests/test_fusion_example_working.py`

Your 8 tests with the new names. One test changed: the old `n_cams / 4` confidence test is now "a left out camera's confidence does not count".

**Compare it with your `tests/test_fusion.py`** and update yours the same way.

### 3. `scripts/fusion/fuse_session_example_working.py`

New. The script that turns the 4 world CSVs into `fused.csv`, with a lap number on every row. About 150 lines. The start line is in `configs/laps.yaml`.

| Part | What it does | Step below |
|---|---|---|
| `CAMERAS`, `STEP_MS = 40`, `OUTLIER_M = 0.10` | settings at the top | |
| `read_flash(session)` | reads `flash_ms` from `session.yaml` | 1 |
| `read_camera(path, flash_ms)` | reads one world CSV, syncs the time on the flash, drops rows before it | 2 |
| `snap_to_grid(rows)` | puts every row on its nearest 40 ms grid point | 3 |
| `main()` | reads all cameras, calls `fuse_positions`, writes `fused.csv`, prints a summary | 4 and 5 |
| `side`, `crossed(line, a, b)` | checks if the car went over the start line between two positions, and which way | 6 |
| `add_laps(fused, line)` | gives every row its lap number | 6 |
| `round_or_empty(value)` | 4 decimals, or an empty cell for unknown | 5 |

**Write your own `scripts/fusion/fuse_session.py`.** Follow the steps below and look at this file when you are stuck.

### 4. `scripts/fusion/plot_fused_example_working.py`

New. Draws `fused.csv` on top of the track map and saves `fused_check.png` in the session folder. About 50 lines, all in `main()`: read the rows, draw the tape and the white line from `track.yaml`, draw the car dots coloured by `spread_m`, save.

**Write your own `scripts/fusion/plot_fused.py`.** This one is short, so it is fine to follow the example closely.

### Your own files

`src/penalty_system/fusion/fuse.py` and `tests/test_fusion.py` are as you wrote them. They were only moved from `src/id24/` into the project package, so they now import from `penalty_system`.

## Your task

1. Update `src/penalty_system/fusion/fuse.py` with the changes below. Use example 1.
2. Update `tests/test_fusion.py` to the new names. Use example 2.
3. Write `scripts/fusion/fuse_session.py`, steps 1 to 6 below. Use example 3.
4. Write `scripts/fusion/plot_fused.py`. Use example 4.
5. Check that your `fused.csv` is the same as the example's (see "Check against the example").
6. When it is the same, delete the four `_example_working` files.

Keep the style of `scripts/fusion/detections_to_world.py`: short functions, `argparse` for `--session`, folders from `config`. If you use Claude Code, give it this doc and the example files and ask it to explain them step by step.

## Changes to `fuse.py`

The logic stays the same. The names change so they follow the rest of the pipeline:

| Before | Now | Why |
|---|---|---|
| `time_s` | `time_ms` | ms everywhere in the pipeline |
| `n_cams` | `cameras` | the column name in `fused.csv` |
| `confidence` = `n_cams / 4` | `confidence` = average YOLO confidence of the cameras used | `confidence` means the YOLO confidence in every file, and a left out camera does not count |
| `expected_cameras` | removed | only used for the old confidence |
| outlier limit 0.05 m | 0.10 m | cameras are often 5 to 10 cm apart on the moving car, 5 cm would leave out good cameras |

For the confidence, each observation also gets a `confidence` key, the YOLO confidence of that camera's row.

## What `fuse_session.py` does

```
uv run python scripts/fusion/fuse_session.py --session 2026-10-13_s01_track2_centre
uv run python scripts/fusion/plot_fused.py --session 2026-10-13_s01_track2_centre
```

### Step 1. Read the flash times

Open `data/raw/<session>/session.yaml` and take `flash_ms`. Get the folder from `config.raw_dir(config.load_config())`, so it also works when the data is on an external drive (`DATA_DIR` in `.env`).

### Step 2. Read each camera and sync

Read `world/camN.csv` and compute `synced = time_ms - flash_ms[cam]` for every row. Now 0 is the flash for every camera. Drop rows with `synced < 0`, they are before the start. Skip a camera without a file.

### Step 3. Put each row on the time grid

Exact times never match between cameras. On the centre session only 1 moment out of about 2200 has the same time in all 4 cameras. So move every row to its nearest point on a grid of 0, 40, 80, 120 ms ... (`STEP_MS = 40`, about one frame per camera).

```
grid_ms = round(synced / STEP_MS) * STEP_MS
1987 -> 49.7 -> 50 -> 2000
2026 -> 50.65 -> 51 -> 2040
```

`round` means a row is always within 20 ms of its grid point. If two rows of one camera land on the same point, keep the closer one. A dict per camera `{grid_ms: row}` makes this easy.

### Step 4. Combine the cameras

Call `fuse_positions` with every grid point from 0 to the last one, `list(range(0, last + STEP_MS, STEP_MS))`, and one observation per camera per grid point. For each grid point it:

1. takes the cameras that have a row there
2. leaves out a camera that is more than 0.10 m from the others, but only when it is clear which one is wrong
3. averages `x_m`, `y_m` and `confidence` of the cameras that are left
4. gives `cameras` (how many were used), `spread_m` (largest distance between two of them) and `status`

A grid point that no camera saw becomes `unknown`.

### Step 5. Write `fused.csv`

`data/processed/<session>/fused.csv`, one row per grid point. The columns are described in **`fusion_penalties.md`**, the contract between fusion and penalties. Round numbers to 4 decimals and write an unknown value as an empty cell.

Print a short summary at the end, for example `1707 grid points, 1707 measured, median spread 0.063 m`.

Then run `plot_fused.py` to make `fused_check.png`, and put both files on OneDrive in the same folder, `data/processed/<session>/`. Penalties downloads them from there.

### Step 6. Add the lap number

`fused.csv` gets one more column, `lap`. The start line is in `configs/laps.yaml`, set by hand across the right straight, just ahead of where the car starts:

```yaml
start_line: [[0.2, 0.75], [2.4, 0.75]]
```

Go through the rows in order and look at each step from the last measured position to the next:

1. `crossed` checks if that step went over the start line, between its two ends, and in which direction. It uses `side`, which says on which side of a line a point is.
2. The first crossing sets the driving direction, so it works both ways round the track.
3. Forwards over the line: `lap += 1`. Backwards over the line: `lap -= 1`. So a car going back and forth over the line, or a position that jitters on it, does not add laps.
4. Before the first crossing `lap` is 0, the way to the start. `unknown` rows keep the lap of the row before.

The line reaches past both tapes, so a car that is off the track at that moment is still counted. Both sessions give 5 full laps, then a short last part after the finish.

## Check against the example

Both write to the same `fused.csv`, so keep a copy of the example's result first:

1. Run `fuse_session_example_working.py` and copy `fused.csv` to `fused_example.csv`.
2. Run your `fuse_session.py`.
3. Compare: `git diff --no-index --stat fused_example.csv fused.csv`. No output means they are the same.
4. Run both test files: `uv run --with pytest pytest tests/`.

## Result on the centre session

| | |
|---|---|
| Grid points | 1707, so 68.2 s after the flash |
| Measured | all 1707. When one camera skips frames another one covers it |
| Cameras used | 4 in 737 rows, 3 in 716, 2 in 231, 1 in 23 |
| `spread_m` | median 0.063 m, 90 % under 0.10 m, highest 0.21 m |
| `confidence` | median 0.91, lowest 0.66 |

`spread_m` is the largest distance between any two of the cameras used. With 4 cameras that is the worst of 6 pairs, so it is higher than the 3 to 5 cm of a single pair. It is highest at the seams between cameras, where the car is at the edge of a picture.

## How to check a new session

1. Run `fuse_session.py`. Most rows should be `measured` and the median spread about 0.05 to 0.07 m.
2. Run `plot_fused.py`. The dots should follow the track.
3. A lot of `unknown` rows or a path off the track means a problem before fusion: detection, calibration or a wrong `flash_ms`.
