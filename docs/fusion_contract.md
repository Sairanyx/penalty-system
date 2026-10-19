# Fusion input/output contract

This document defines the expected data contract for the fusion stage.

## Purpose

The fusion stage takes per-camera detections and combines them into one world-space estimate of the car position for each timestamp.

The fusion stage sits between detection and penalty in the processing pipeline:

`capture -> calibration -> detection -> fusion -> penalty`

## Input: per-camera detections

`fuse_positions(times, observations, *, outlier_threshold_m=0.05,
expected_cameras=4)` expects:

- `times`: a list of timestamps in seconds; matching is exact for now
- `observations`: a list of camera observations
- `outlier_threshold_m`: maximum pairwise distance within a consensus group,
  in metres (default 0.05 m)
- `expected_cameras`: number of cameras used to normalize confidence (default 4)

Each observation must follow this structure:

```python
{
    "camera": "cam1",
    "time_s": 0.0,
    "x_m": 1.25,
    "y_m": 2.50,
}
```

Where:
- `camera`: camera identifier, such as `cam1`, `cam2`, `cam3`, `cam4`
- `time_s`: timestamp in seconds
- `x_m`: x position in metres in the world coordinate system
- `y_m`: y position in metres in the world coordinate system

## Output: fused trajectory

The function returns a list of fused positions, one for each timestamp in `times`.

Each fused result has this structure:

```python
{
    "time_s": 0.0,
    "x_m": 1.25,
    "y_m": 2.50,
    "n_cams": 3,
    "spread_m": 0.35,
    "confidence": 0.75,
    "status": "measured",
}
```

Field meanings:
- `time_s`: timestamp in seconds
- `x_m`: fused x position in metres, or `None` if no valid reading exists
- `y_m`: fused y position in metres, or `None` if no valid reading exists
- `n_cams`: number of valid camera observations used in the fuse
- `spread_m`: maximum pairwise distance between valid observations, or `None` if not enough data
- `confidence`: a value in the range `[0.0, 1.0]`, based on the number of
  accepted observations divided by `expected_cameras`; `None` means no valid reading
- `status`: either `"measured"` or `"unknown"`

## Rules

- Fusion is performed per timestamp.
- If no camera sees the car at a timestamp, the result should be `status="unknown"` and all position fields should be `None`.
- A camera may be rejected only when one unique majority group is within
  `outlier_threshold_m` pairwise distance. If the readings are ambiguous, all
  are retained and their spread exposes the disagreement.
- A camera may contribute at most one observation per timestamp. Duplicate
  camera observations raise `ValueError`.
- With only two cameras, neither reading is rejected because there is no
  majority to identify which one is wrong.
- Confidence should reflect how much of the system contributed to the final estimate.

## Example

```python
observations = [
    {"camera": "cam1", "time_s": 0.0, "x_m": 0.0, "y_m": 0.0},
    {"camera": "cam2", "time_s": 0.0, "x_m": 0.2, "y_m": 0.0},
    {"camera": "cam3", "time_s": 0.0, "x_m": 0.1, "y_m": 0.0},
]

trajectory = fuse_positions([0.0], observations)
# trajectory[0] == {
#     "time_s": 0.0,
#     "x_m": 0.1,
#     "y_m": 0.0,
#     "n_cams": 3,
#     "spread_m": 0.2,
#     "confidence": 0.75,
#     "status": "measured",
# }
```
