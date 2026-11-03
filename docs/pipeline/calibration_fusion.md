# Calibration to fusion

What fusion gets from calibration, what it needs to do and why.

- **Fusion (Shahana):** read this first, then `fusion_penalties.md` for exactly what you give to penalties.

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

## What fusion does

Two files do the work:

```
scripts/fusion/fuse_session.py        reads the CSVs, syncs them, puts them on a time grid, writes fused.csv
src/penalty_system/fusion/fuse.py     fuse_positions: combines the cameras at one grid time
```

```
uv run python scripts/fusion/fuse_session.py --session 2026-10-13_s01_track2_centre
uv run python scripts/fusion/plot_fused.py --session 2026-10-13_s01_track2_centre
```

### Step 1. Read the flash times

`read_flash` opens `data/raw/<session>/session.yaml` and takes `flash_ms`. The folder comes from `config`, so it also works when the data is on an external drive (`DATA_DIR` in `.env`).

### Step 2. Read each camera and sync

`read_camera` reads `world/camN.csv` and computes `synced = time_ms - flash_ms[cam]` for every row. Now 0 is the flash for every camera. Rows with `synced < 0` are before the start and are dropped. A camera without a file is skipped.

### Step 3. Put each row on the time grid

Exact times never match between cameras. On the centre session only 1 moment out of about 2200 has the same time in all 4 cameras. So every row is moved to its nearest point on a grid of 0, 40, 80, 120 ms ... (`STEP_MS = 40`, about one frame per camera).

```
grid_ms = round(synced / STEP_MS) * STEP_MS
1987 -> 49.7 -> 50 -> 2000
2026 -> 50.65 -> 51 -> 2040
```

`round` means a row is always within 20 ms of its grid point. If two rows of one camera land on the same point, `snap_to_grid` keeps the closer one.

### Step 4. Combine the cameras

`fuse_positions` gets every grid point from 0 to the last one, and one observation per camera per grid point. For each grid point it:

1. takes the cameras that have a row there
2. leaves out a camera that is more than 0.10 m from the others (`OUTLIER_M`), but only when it is clear which one is wrong
3. averages `x_m`, `y_m` and the YOLO `confidence` of the cameras that are left
4. gives `cameras` (how many were used), `spread_m` (largest distance between two of them) and `status`

A grid point that no camera saw becomes `unknown`.

### Step 5. Write `fused.csv`

`data/processed/<session>/fused.csv`, one row per grid point. The columns are described in **`fusion_penalties.md`**, the contract between fusion and penalties. Numbers are rounded to 4 decimals and an unknown value is an empty cell.

## Changes to `fuse.py`

Shahana's `fuse_positions` was moved from `src/id24/fusion/` to `src/penalty_system/fusion/`. The logic is the same, the names now follow the pipeline:

| Before | Now | Why |
|---|---|---|
| `time_s` | `time_ms` | ms everywhere in the pipeline |
| `n_cams` | `cameras` | the column name in `fused.csv` |
| `confidence` = `n_cams / 4` | `confidence` = average YOLO confidence of the cameras used | `confidence` means the YOLO confidence in every file, and a left out camera does not count |
| `expected_cameras` | removed | only used for the old confidence |
| outlier limit 0.05 m | 0.10 m | cameras are often 5 to 10 cm apart on the moving car, 5 cm would leave out good cameras |

`tests/test_fusion.py` has the same 8 tests with the new names. Run them with `uv run --with pytest pytest tests/test_fusion.py`.

## Result on the centre session

| | |
|---|---|
| Grid points | 1707, so 68.2 s after the flash |
| Measured | all 1707. When one camera skips frames another one covers it |
| Cameras used | 4 in 737 rows, 3 in 716, 2 in 231, 1 in 23 |
| `spread_m` | median 0.063 m, 90 % under 0.10 m, highest 0.21 m |
| `confidence` | median 0.91, lowest 0.66 |

`spread_m` is the largest distance between any two of the cameras used. With 4 cameras that is the worst of 6 pairs, so it is higher than the 3 to 5 cm of a single pair. It is highest at the seams between cameras, where the car is at the edge of a picture.

`plot_fused.py` draws `fused.csv` on top of the track map (`fused_check.png` in the session folder). The 5 laps follow the white line.

## How to check a new session

1. Run `fuse_session.py`. Most rows should be `measured` and the median spread about 0.05 to 0.07 m.
2. Run `plot_fused.py`. The dots should follow the track.
3. A lot of `unknown` rows or a path off the track means a problem before fusion: detection, calibration or a wrong `flash_ms`.
