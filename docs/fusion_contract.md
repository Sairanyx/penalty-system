# Fusion input/output contract

Fusion reads per-camera world positions in metres, synchronizes camera clocks
to the session flash, snaps observations to a shared 40 ms grid, and writes one
row per grid point for the penalty stage.

## Input files

- `data/raw/<session>/session.yaml` contains `flash_ms`, a mapping from camera
  name to the flash timestamp in that camera's clock.
- `data/processed/<session>/world/camN.csv` contains `time_ms`, `x_m`, `y_m`,
  and `confidence` columns. `time_ms` is in the individual camera's clock.

For each row, fusion calculates `synced_ms = time_ms - flash_ms[camera]`, drops
pre-flash rows, and snaps the rest to the nearest 40 ms grid point. If multiple
rows from one camera land on a point, it keeps the closest row.

## Fusion function

`fuse_positions(times, observations, outlier_threshold_m=0.10)` expects
observations already synced and aligned to a shared grid. Each observation is:

```python
{
    "camera": "cam1",
    "time_ms": 0,
    "x_m": 1.25,
    "y_m": 2.50,
    "confidence": 0.92,
}
```

The function returns one row per requested timestamp. It averages the
positions and YOLO confidence for accepted cameras. A unique majority cluster
within 0.10 m can reject outliers; ambiguous readings are all retained.

## Output file

`scripts/fusion/fuse_session.py --session <session>` writes
`data/processed/<session>/fused.csv` with these columns:

```text
time_ms,x_m,y_m,confidence,cameras,spread_m,status,lap
```

- `time_ms` is milliseconds since the flash.
- `x_m`, `y_m` are the fused world position in metres.
- `confidence` is the mean YOLO confidence of the cameras used.
- `cameras` is the number of accepted cameras.
- `spread_m` is the largest pairwise distance among accepted positions.
- `status` is `measured` or `unknown`; unknown values are empty cells.
- `lap` is the signed crossing count at `configs/laps.yaml`'s start line.

The script also writes four-decimal numeric values and includes unknown grid
points so downstream processing sees a continuous timeline.
