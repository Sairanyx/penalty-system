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

## What is already done

Your `fuse.py` is now in the project package:

```
src/penalty_system/fusion/fuse.py     (moved from src/id24/fusion/fuse.py, code not changed)
tests/test_fusion.py                  (import changed to penalty_system, all 8 tests pass)
```

`fuse_positions` does the combining well: average, outlier rejection, number of cameras, spread and status.

## What is missing

`fuse_positions` needs times that match exactly. Real camera times never do. On the centre session only 1 moment out of about 2200 has the exact same time in all 4 cameras. So almost every row comes out `unknown` if the CSVs go in directly.

The missing part is one script that reads the CSVs, syncs them, puts them on a shared time grid and then calls `fuse_positions`.

## To do: `scripts/fusion/fuse_session.py`

Work on the branch `feat/fusion-session`. Look at `scripts/fusion/detections_to_world.py` for the style: short functions, `argparse` for `--session`, folders from `config`.

```
uv run python scripts/fusion/fuse_session.py --session 2026-10-13_s01_track2_centre
```

### Step 1. Read the flash times

- Open `data/raw/<session>/session.yaml` with `yaml.safe_load` and take `flash_ms`.
- Get the folder with `config.raw_dir(config.load_config()) / session`. This also works when the data is on an external drive (`DATA_DIR` in `.env`).

### Step 2. Read each camera and sync

- For each of `cam1` ... `cam4` read `data/processed/<session>/world/camN.csv` with `csv.DictReader`.
- Skip a camera if its file is missing.
- For every row: `synced = float(time_ms) - flash_ms[cam]`. Now 0 is the flash for every camera.
- Drop rows with `synced < 0`. They are before the start.

### Step 3. Put each row on the time grid

The grid is 0, 40, 80, 120 ms ... (`STEP_MS = 40`, about one frame per camera).

Do not search for the closest row per grid point. Turn it around: send each row to its nearest grid point.

```
grid_ms = round(synced / STEP_MS) * STEP_MS
1987 -> 49.7 -> 50 -> 2000
2026 -> 50.65 -> 51 -> 2040
```

`round` means a row is always within 20 ms of its grid point. If two rows of one camera land on the same grid point, keep the one closer to it. A dict per camera `{grid_ms: row}` makes this easy.

### Step 4. Call `fuse_positions`

- `times`: every grid point from 0 to the last one, `list(range(0, last + STEP_MS, STEP_MS))`. Include points with no camera, so gaps show up as `unknown`.
- `observations`: one dict per camera per grid point, `{"camera": cam, "time_s": grid_ms, "x_m": x, "y_m": y}`. The key is called `time_s` in your code but we put ms in it. It only has to match `times` exactly.
- `fuse_positions(times, observations, outlier_threshold_m=0.10)`. Use 0.10 m, not 0.05 m. Two cameras are normally 3 to 5 cm apart on the moving car, so 5 cm would reject good cameras.

### Step 5. Write `fused.csv`

Write `data/processed/<session>/fused.csv`, one row per grid point, exactly as described in **`fusion_penalties.md`**. That doc is the contract between you and penalties, so read it next.

How the columns come from `fuse_positions`:

| Column in `fused.csv` | From |
|---|---|
| `time_ms` | `time_s` |
| `x_m`, `y_m` | `x_m`, `y_m` |
| `confidence` | your script, see below |
| `cameras` | `n_cams` |
| `spread_m` | `spread_m` |
| `status` | `status` |

**The `confidence` column.** `fuse_positions` does not pass the YOLO confidence through, and its own `confidence` field is `n_cams / 4`, which is not the same thing. Do not write that one. Instead keep the `confidence` of each row from step 3 and write the average of the cameras at that grid point. For demo 1 it is fine that this also counts a camera that the outlier step left out.

Round `x_m`, `y_m`, `confidence`, `spread_m` to 4 decimals. Write `None` as an empty cell.

Print a short summary at the end, for example `2010 grid points, 1890 measured, median spread 0.041 m`.

### Check that it works

1. Run it on `2026-10-13_s01_track2_centre`.
2. Most rows should be `measured`. The median `spread_m` should be about 0.03 to 0.06 m.
3. Plot `x_m`, `y_m` with matplotlib. It should look like the track, 5 laps on top of each other.
4. `uv run --with pytest pytest tests/test_fusion.py` still passes.
