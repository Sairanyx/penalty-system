# Part 4 - Fusion and tracking

Owner: Fusion and tracking role.

**Goal:** turn four cameras' detections into one trajectory of the car in
metres.

---

## 1. The job

```
cam1.csv --+
cam2.csv --+   align time -> pixels to metres -> combine -> smooth  -->  trajectory.csv
cam3.csv --+                                                            time, x, y, heading, quality
cam4.csv --+
```

Inputs: detection CSVs (Part 3), calibration (Part 2), sync offsets
(Part 1). Output: `trajectory.csv`, the only thing Part 5 reads.

We combine **numbers, not images**. Videos are never stitched.

---

## 2. Step 1 - One timeline

Use `sync_frames` from `session.yaml`:

```
common time = (frame - sync_frame) / fps
```

Different or variable frame rates: match each camera to the nearest time
step, or interpolate between frames (`pandas.merge_asof`).

---

## 3. Step 2 - Pixels to metres

Per camera, using Part 2 with the marker height:

```python
x, y, _ = pixel_to_world(u, v, K, dist, R, tvec, h=0.12)
```

Same for the front point, to get heading in metres. All cameras now share
one coordinate system.

---

## 4. Step 3 - Combine cameras

At each time step, e.g.:

```
cam1: (2.31, 1.12)   cam2: (2.34, 1.10)   cam3: (2.29, 1.13)   cam4: not found
```

| Method | How | Pros | Cons |
|--------|-----|------|------|
| Average | Mean | Simplest | One bad camera drags it |
| Median | Middle value | Ignores one outlier | Same as average with 2 cameras |
| Weighted average | Trust confidence, steep angle, proximity | Uses best cameras most | Weights to tune |
| **Outlier rejection + average** | Drop > 5 cm from median, average the rest | Robust and precise | One threshold |
| **Triangulation** | 3D point closest to all camera rays | No height assumption, checks calibration | 2+ cameras, more maths |

### Triangulation

Each camera gives a ray (Part 2). Rays from different cameras cross at the
car. With small errors they never meet exactly, so take the point closest
to all of them:

```python
def triangulate(origins, directions):
    """Point closest to all rays. origins/directions: 3D vectors in world."""
    A, b = np.zeros((3, 3)), np.zeros(3)
    for c, d in zip(origins, directions):
        d = d / np.linalg.norm(d)
        P = np.eye(3) - np.outer(d, d)     # projects perpendicular to the ray
        A += P
        b += P @ c
    return np.linalg.solve(A, b)           # [x, y, z], z should be ~0.12 m
```

If z comes out at the marker height, the calibration is confirmed.

### Heading

Angles cannot be averaged directly (mean of 359 and 1 degrees is not 180):

```python
heading = np.arctan2(np.mean(np.sin(angles)), np.mean(np.cos(angles)))
```

**Recommendation:** outlier rejection + average for the demo. Triangulation
as a check, later as the main method.

---

## 5. Step 4 - Tracking over time

Problems: jitter, gaps (no camera found the car), single-frame glitches.
Key fact: **the car cannot teleport**, so neighbouring frames help each
other.

| Method | How | Notes |
|--------|-----|-------|
| Moving average | Mean over ~5 frames | Rounds corners, delays path |
| Savitzky-Golay | Small curve fitted over a window | Smooths, keeps shape |
| Kalman filter | Predict from speed, correct with measurement | Classic, handles gaps |
| **Kalman smoother (RTS)** | Kalman forward, then backward | **Offline only, most accurate** |

### Kalman filter in short

State `[x, y, vx, vy]`. Every frame:

1. **Predict** - where it should be, from last position and speed
2. **Update** - blend prediction and measurement, trusting whichever is
   more certain

No measurement: just predict. A glitch far from the prediction gets little
weight.

### Gaps

- Short (< ~0.3 s): fill with the smoother, mark `interpolated`
- Long: mark `unknown`. **Never penalise an invented position.**

**Recommendation:** no smoothing in the demo. Add the RTS smoother once the
raw path works.

---

## 6. Accuracy

When 2+ cameras see the car, their disagreement is the system accuracy.

- Per frame: spread between cameras
- Per session: median and 95th percentile spread - **the headline number**
- Coverage map: how many cameras see each part of the track

### Diagnostics

| Pattern | Likely cause | Fix in |
|---------|--------------|--------|
| Disagreement grows with speed | Sync | Part 1 |
| One camera always offset the same way | Calibration or camera moved | Part 2 |
| Offset away from camera, larger for slanted views | Wrong marker height `h` | Part 2 / 3 |
| Random scatter | Detection noise | Part 3 |

---

## 7. Output format

```
time_s, x, y, heading_deg, n_cams, spread_m, status
61.333, 2.312, 1.118, 34.8, 3, 0.021, measured
61.367, 2.338, 1.131, 35.1, 0,      , interpolated
61.400, , , , 0, , unknown
```

`status`: `measured` | `interpolated` | `unknown`. Part 5 skips `unknown`.

---

## 8. Demo-first steps

1. One camera - no fusion, pixel to metres only
2. Two cameras - align, average, first spread number
3. All four + outlier rejection
4. Smoother + gap handling
5. Triangulation as a check

Can start before cameras exist: generate a fake path, add noise and gaps,
check fusion recovers it.

---

## 9. Libraries

| Library | Used for |
|---------|----------|
| **NumPy** | Averages, rays, triangulation |
| **pandas** | Join camera tables on time (`merge_asof`), trajectory CSV |
| **SciPy** | `savgol_filter`, least squares |
| **filterpy** | `KalmanFilter`, `rts_smoother` (or ~40 lines of our own) |
| **Matplotlib** | Path on track, spread over time, coverage map |

---

## 10. Deliverables

1. Time alignment from sync offsets
2. Fusion (outlier rejection + average, later triangulation)
3. Smoother and gap handling
4. `trajectory.csv` for Part 5
5. Accuracy report: spread statistics, coverage map, diagnostics

---

## 11. Open questions

- [ ] Outlier threshold - 5 cm a good start?
- [ ] Longest gap we are willing to fill?
- [ ] Do all cameras run at the same fps?
- [ ] Marker height on the car (measure once fitted)
