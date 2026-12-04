# Fusion

Fusion turns camera detections into one shared path for a recorded car session. It aligns camera timings, combines their world positions, assigns laps from the configured start line, and creates CSV files and plots that can be checked by the team.

## How to run it

Run these commands from the repository root after the session's camera detections have been converted to world positions:

```bash
uv run python scripts/fusion/fuse_session.py --session <session-name>
uv run python scripts/fusion/plot_fused.py --session <session-name>
```

Replace `<session-name>` with the folder name under `data/processed/`, for example `2026-10-13_s03_track2_touch`. Run `fuse_session.py` first; it writes the fused CSV files. Then run `plot_fused.py` to create the maps from the full-session `fused.csv`.

All steps at once: `uv run python scripts/run_all.py --session <session-name>`

If `DATA_DIR` is set, the data folders are resolved under that directory instead of the repository root.

## Inputs

For a session called `<session-name>`, fusion reads:

- `data/processed/<session-name>/world/cam1.csv` through `cam4.csv`. Each file needs `time_ms`, `x_m`, `y_m`, and `confidence` columns.
- `data/raw/<session-name>/session.yaml`, which contains flash timing offsets under `flash_ms`.
- `configs/laps.yaml`, which defines the start line in world coordinates.
- `configs/track.yaml`, which defines the track map used by the plots.

Camera files or flash offsets that are missing are skipped. Fusion stops with an error if there are no camera positions after the flash.

## How it works

### Synchronization and time grid

For each camera, the flash offset is subtracted from every timestamp. Samples before the flash are discarded. The remaining samples are snapped to the nearest **40 ms** grid point. If multiple samples from the same camera land on one grid point, the sample closest to that point is kept.

### Combining camera positions

At each grid time, available camera positions are combined into one world position. With three or more camera readings, the system rejects an outlier only when it finds one unique majority cluster whose positions are within **0.10 m** of each other. The accepted camera positions are averaged, and their confidence values are averaged as well. The `spread_m` value records the greatest distance between the accepted positions.

Grid times with no usable camera observation are kept with `status=unknown`. Their position and confidence fields are empty. Unknown rows do not affect lap counting.

### Lap counting

The configured `start_line` in `configs/laps.yaml` is used to detect crossings. The first observed crossing direction establishes the forward direction. A crossing in that direction adds one to the lap number; a crossing in the opposite direction subtracts one. Lap 0 is before the first crossing. Positions exactly on the line do not count as crossings by themselves. The line stops at the inner tape.

The highest lap number is labeled **“not finished”** because the recording does not show a later crossing to establish that another lap was completed. A final lap may therefore contain only part of a track loop.

## Outputs

The scripts write under `data/processed/<session-name>/`:

```text
fused.csv                         full-session positions
fused_check.png                   full-session path on the track
fused_laps.png                    all lap maps in one figure
laps/
  lap0/
    fused.csv
    fused_check.png
  lap1/
    fused.csv
    fused_check.png
  ...
```

Lap 0 is labeled **“before start.”** Every lap number present in the data gets its own CSV and map, including the final unfinished lap.

Every fused CSV has these columns:

| Column | Meaning |
| --- | --- |
| `time_ms` | Time after flash, snapped to the 40 ms grid. |
| `x_m`, `y_m` | Fused position in world metres; empty for unknown rows. |
| `confidence` | Mean confidence of the camera observations used; empty for unknown rows. |
| `cameras` | Number of camera observations used. |
| `spread_m` | Greatest distance between used camera positions; empty with fewer than two. |
| `status` | `measured` when a position is available, otherwise `unknown`. |
| `lap` | Lap number assigned at that time. |

## Reading the plots

`fused_check.png` shows the measured positions for the whole session. Each `laps/lapN/fused_check.png` shows one lap, and `fused_laps.png` places the lap maps side by side. Every map shows the configured start line as a thick black line. Position colors represent camera spread; smaller spread means the cameras agreed more closely.

Use the individual lap maps to check whether each path follows one loop of the track. Use the combined map to compare laps and spot differences in the paths.

## Limitations

Lap counting depends on measured positions crossing the configured start line. A missed crossing or noisy position near the line can shift later lap numbers. Check the maps when reviewing a new session, especially if the car stops or the recording ends near the start line. Start the car about 30 cm before the line.
