# Fusion to penalties

The contract between fusion and penalties: the file `fused.csv`, what is in it and where to find it.

- **Fusion:** this is exactly what your `fuse_session.py` must write. Read `calibration_fusion.md` first for how to make it.
- **Penalties:** this is your input. Then read `penalties_final.md` for what you do with it.

```
world/camN.csv + session.yaml  ->  fusion  ->  fused.csv + fused_check.png  ->  penalties
```

## Where to find the files

The centre session `2026-10-13_s01_track2_centre`, 5 laps driven on the white line, is ready. It is on OneDrive, from the link I emailed last week, with the same folders as in the repo:

```
data/processed/2026-10-13_s01_track2_centre/fused.csv          the car track
data/processed/2026-10-13_s01_track2_centre/fused_check.png    fused.csv drawn on the track map
```

Put the `data/` folder in the repo, or put the path of the folder that holds `data/` in your `.env` as `DATA_DIR`. The scripts find it through `config`.

Right now these files are made by the working example:

```
uv run python scripts/fusion/fuse_session_example_working.py --session 2026-10-13_s01_track2_centre
uv run python scripts/fusion/plot_fused_example_working.py --session 2026-10-13_s01_track2_centre
```

When `fuse_session.py` and `plot_fused.py` are finished they make the same files, with the same columns.

## fused.csv

One row every 40 ms, from the flash (0) to the end of the recording. These are the first rows of the centre session, where the car is still standing:

```
time_ms,x_m,y_m,confidence,cameras,spread_m,status
0,1.1456,0.8217,0.9153,4,0.0547,measured
40,1.1456,0.8217,0.9155,4,0.0547,measured
80,1.1456,0.8217,0.9155,4,0.0547,measured
```

A moment no camera saw looks like this:

```
120,,,,0,,unknown
```

| Column | What | Why penalties needs it |
|---|---|---|
| `time_ms` | time since the flash in ms, the same for all cameras | to say when a penalty happened |
| `x_m`, `y_m` | centre of the car on the floor in metres, empty when unknown | compared with `configs/track.yaml`, same metres |
| `confidence` | average YOLO confidence of the cameras used, 0 to 1 | a low value can mean a wrong detection |
| `cameras` | how many cameras were used | 1 camera is less trustworthy |
| `spread_m` | largest distance between two of the cameras used, empty with 1 camera | shows how much the cameras agreed |
| `status` | `measured` or `unknown` | tells penalties which rows to use |

The names follow the rest of the pipeline: `time_ms` is always ms, `_m` means metres, `confidence` is always how sure YOLO was.

## Rules

**For fusion, when you write it:**

- One row for every grid point, also the `unknown` ones, so the timeline has no holes.
- Numbers rounded to 4 decimals, an unknown value is an empty cell.
- Save it as `data/processed/<session>/fused.csv` and put it on OneDrive in the same folder, together with `fused_check.png`.

**For penalties, when you read it:**

- Skip every `unknown` row. No camera saw the car then. Do not count it as a touch and do not reuse the last position.
- Read the columns by name with `csv.DictReader`, not by position.

## What the centre session looks like

| | |
|---|---|
| Rows | 1707, so 68.2 s after the flash |
| `measured` | all 1707, this session has no `unknown` rows |
| `cameras` | 4 in 737 rows, 3 in 716, 2 in 231, 1 in 23 |
| `spread_m` | median 0.063 m, 90 % under 0.10 m, highest 0.21 m |
| `confidence` | median 0.91, lowest 0.66 |

Open `fused_check.png` to see it: the 5 laps follow the white line. The colour is `spread_m`. It is highest at the seams between cameras, where the car is at the edge of a picture.
