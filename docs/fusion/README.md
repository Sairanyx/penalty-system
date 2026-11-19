# Fusion

Fusion combines camera detections into one car position for each point on a shared 40 ms timeline. It also assigns lap numbers from the configured start line and creates whole-session and per-lap outputs.

## How to run it

After preparing camera world-coordinate CSVs for a session, run:

```bash
uv run python scripts/fusion/fuse_session.py --session <session-name>
uv run python scripts/fusion/plot_fused.py --session <session-name>
```

The session name is the folder name under `data/processed/`. `DATA_DIR` can point the project at another data root.

## Inputs and outputs

Fusion reads `data/processed/<session>/world/cam1.csv` through `cam4.csv` and the camera flash offsets from `data/raw/<session>/session.yaml`. Each world CSV supplies `time_ms`, `x_m`, `y_m`, and `confidence`. Flash offsets are subtracted and pre-flash samples are discarded.

The scripts write:

- `fused.csv` and `fused_check.png` for the full session.
- `fused_laps.png`, a grid of the lap maps.
- `laps/lapN/fused.csv` and `laps/lapN/fused_check.png` for every lap number present, including lap 0.

Every fused CSV has these columns:

| Column | Meaning |
| --- | --- |
| `time_ms` | Time after the flash on the 40 ms grid. |
| `x_m`, `y_m` | Fused world position in metres; empty for unknown positions. |
| `confidence` | Mean confidence of the camera samples used; empty when unknown. |
| `cameras` | Number of camera samples used. |
| `spread_m` | Greatest distance between used camera samples; empty with fewer than two. |
| `status` | `measured` when a position is available, otherwise `unknown`. |
| `lap` | Lap number at that time. Lap 0 is before the first start-line crossing. |

## How it works

Each camera sample is snapped to the closest 40 ms point. When multiple samples from one camera land on the same point, the sample closest to that point is kept. At a timestamp, camera positions are combined; a group is rejected as an outlier only when there is a unique majority cluster within 0.10 m. The fused position is the mean of the accepted positions. If no camera has a sample, the timestamp remains in the output with `status=unknown`. Unknown points do not affect lap counting.

Lap counting uses `start_line` in `configs/laps.yaml`. A crossing in the first observed direction adds one lap; a crossing in the opposite direction subtracts one. Points exactly on the line do not count as crossings on their own. Lap 0 is shown as “before start”; the highest lap number is shown as “not finished” because it has not yet been followed by another crossing.

The plots show the track, the black start line, and measured fused positions colored by camera spread. `fused_check.png` shows the full session, each `lapN/fused_check.png` shows one lap, and `fused_laps.png` places the lap maps side by side.

## Limitations

Lap counting depends on positions crossing the configured line. A missed or noisy crossing can affect later lap numbers. The highest lap is treated as unfinished because the data does not indicate whether the recording stopped immediately after a completed crossing.
