# Part 5 - Track and penalty rules

Owner: Track and penalty role.

**Goal:** Track 2 looked after and mapped, and a penalty engine that turns
the car's path into penalties.

- **A. Physical track** - Track 2 fixed, clean, documented
- **B. Track map** - the tape as lines in metres, once
- **C. Penalty engine** - path + map + rules = penalties, every session

---

## A. Physical track - Track 2

Puzzle pieces, orange tape on the edges, white tape as the centre line.
**Stays assembled for the project, disassembled afterwards.** If a piece
moves, the map is wrong.

### Responsibilities

| Task | How |
|------|-----|
| **Number the pieces** | Grid IDs (rows A, B, C, columns 1, 2, 3 -> `B3`) on the underside, plus ID + orientation arrow in a top corner |
| **Stick to the floor** | Floor-safe carpet tape under, gaffer tape along the edge. Must not shift when the car drives hard. |
| **Floor reference marks** | Tape marks at the outer corners, so it can be rebuilt in the same place |
| **Clean** | Wipe before sessions (dust changes grip and colours), check tape edges |
| **Tape continuity** | Tape lines up across joints, or the map shows breaks |
| **Glare** | Note glossy spots that reflect lights into a camera |
| **Digital map + instructions** | `docs/tracks/track2/` - good enough for someone outside the team to rebuild it |
| **Before disassembly** | Final photos, archive `track.yaml` and calibration, bag pieces with printed instructions |

Any change (piece moved, tape replaced) = **re-extract the map** and note it
in the session log.

---

## B. Track map

### B1. What we need

In world coordinates (metres), stored in `configs/track.yaml`:

- **Outer boundary** - outer orange tape
- **Inner boundary** - inner orange tape
- **Centre line** - white tape
- Optional: **start/finish line**, named **sections** ("turn_2")

### B2. Rule decision: tape has width

```
   track surface   |  orange tape  |   outside
                   |///////////////|
         inner edge ^               ^ outer edge
```

To agree (with Amin), written into `configs/penalties.yaml`:

- **Touch** = a wheel is on the tape (footprint overlaps the band)?
- **Cross** = all wheels past the tape's outer edge (like F1 track limits)?

### B3. Options

| Option | How | Pros | Cons |
|--------|-----|------|------|
| Hand measuring | Tape measure along every edge | No code | Slow on curves, error-prone |
| **Extract from cameras** | Detect tape by colour, convert to metres | Accurate, fast, repeatable | Needs calibration |
| Hybrid | Extract, spot-check with tape measure | Best of both | - |

**Recommendation:** extract + spot-check.

### B4. How extraction works

The tape lies **flat on the floor**, so a floor homography is exact here -
no height problem. Each camera image becomes a **bird's-eye view**
(top-down, e.g. 1 px = 5 mm).

1. Frame of the **empty track** per camera, undistorted (Part 2)
2. **Warp to bird's-eye view** - `cv2.warpPerspective`
3. **Colour mask** in HSV - orange for boundaries, white for centre line
4. **Clean up** - `cv2.morphologyEx` (open removes specks, close fills gaps)
5. **Merge the 4 cameras** into one top-down map
6. **Masks to lines** - `cv2.findContours` for tape edges, `skeletonize`
   for the white centre line
7. **Simplify** (e.g. one point per 2 cm), save to `track.yaml`

```python
hsv = cv2.cvtColor(topdown, cv2.COLOR_BGR2HSV)
orange = cv2.inRange(hsv, (5, 120, 120), (20, 255, 255))     # tune on real images
kernel = np.ones((5, 5), np.uint8)
orange = cv2.morphologyEx(orange, cv2.MORPH_OPEN, kernel)    # remove specks
orange = cv2.morphologyEx(orange, cv2.MORPH_CLOSE, kernel)   # fill small gaps
contours, _ = cv2.findContours(orange, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
```

The merged bird's-eye image doubles as the digital map image
(`layout.png`) with piece numbers drawn on.

### B5. Checks

- **Overlay** extracted lines onto each camera image (`cv2.projectPoints`)
- **Tape-measure 3-5 spots** (e.g. width at straights)
- **Track width** roughly constant along the map - jumps mean extraction
  failed there

---

## C. Penalty engine

### C1. Input and output

```
trajectory.csv (Part 4) --+
track.yaml              --+-->  [ PENALTY ENGINE ]  -->  events.csv, laps.csv, report plot
penalties.yaml          --+
```

Plain code, no model. Every penalty points to a rule, a time and a frame.

### C2. Shapely

| Shapely | Meaning | Used for |
|---------|---------|----------|
| `Point(x, y)` | Position | Car centre |
| `LineString([...])` | Line | Centre line, tape edges |
| `Polygon(shell, holes)` | Area, optionally with holes | Footprint, tape band, drivable area |
| `a.distance(b)` | Shortest distance | Deviation from centre line |
| `a.intersects(b)` | Any overlap | Touch |
| `a.within(b)` | Fully inside | Clean driving |
| `a.buffer(d)` | Grow by `d` metres | Tape band, margins |
| `line.project(point)` | Distance along a line | Lap progress, section |

### C3. Car footprint

```python
from shapely.geometry import Polygon
from shapely import affinity

def footprint(x, y, heading_deg, length=0.38, width=0.185):
    """Car rectangle on the floor. Width = outer wheel to outer wheel."""
    box = Polygon([(-length/2, -width/2), (length/2, -width/2),
                   (length/2,  width/2),  (-length/2, width/2)])
    box = affinity.rotate(box, heading_deg, origin=(0, 0))
    return affinity.translate(box, x, y)
```

- Use **wheel width**, not body width - wheels touch the tape
- Apply the **marker offset** if the marker is not at the car's centre

### C4. Classify every frame

| State | Condition |
|-------|-----------|
| inside | footprint within drivable area, not touching tape |
| touch | footprint intersects the tape band |
| cross | no part of the footprint inside the drivable area |
| unknown | trajectory status `unknown` - skipped |

Plus **deviation** = distance from car centre to the centre line.

### C5. Frames to events (hysteresis)

Penalise **per event**, not per frame.

- Event **starts** at the first frame in touch or cross
- Event **ends** only when the car is back inside by a margin (e.g. 2 cm)
  for a minimum time (e.g. 0.5 s)
- Reaching `cross` at any point = cross (-100), otherwise touch (-50)

Each event records start, end, type, worst depth, section, frame numbers -
so anyone can look at the video.

### C6. Centre-line deviation

| Method | Notes |
|--------|-------|
| **Mean deviation per lap** x factor, with deadband | Simple, easy to explain |
| Deviation per metre driven | Fair regardless of speed |
| Threshold events (> X cm) | Same logic as touch |

**Demo:** mean deviation per lap with a deadband (e.g. 5 cm).

### C7. Laps and score

- Lap = path crosses the start/finish line (segment between consecutive
  positions intersects the line)
- Lap score = event penalties + deviation penalty (sum / worst / mean is
  open)

### C8. Uncertainty

If accuracy is +/-3 cm (Part 4), a 1 cm deep touch may not be real. Mark
events within the error margin as **uncertain** rather than hiding them.

### C9. Output

```
events.csv
session, lap, start_s, end_s, type, max_depth_m, section, uncertain, penalty
2026-10-02_s01, 3, 83.40, 84.10, touch, 0.031, turn_2, no, -50

laps.csv
session, lap, time_s, touches, crosses, mean_dev_m, score
2026-10-02_s01, 3, 14.2, 1, 0, 0.046, -50.5
```

Report plot: track map with the path coloured green / yellow / red
(inside / touch / cross).

---

## Demo-first steps

1. **Fake data:** oval track in `track.yaml`, fake trajectory that touches
   and crosses. Build and test the engine - **no cameras needed**.
2. Track 2 numbered, fixed, documented
3. Extract the real map from one camera, then all four
4. Score a real session
5. Compare with human event annotations (Part 6)

---

## Libraries

| Library | Used for |
|---------|----------|
| **Shapely** 2.x | Footprint, distances, touch / cross (vectorised - fast) |
| **OpenCV** | `warpPerspective`, `inRange`, `morphologyEx`, `findContours` |
| **scikit-image** | `skeletonize` for the centre line |
| **NumPy / pandas** | Trajectory in, events and laps out |
| **PyYAML** | `track.yaml`, `penalties.yaml` |
| **Matplotlib** | Report plot, layout diagram |

---

## Deliverables

1. Track 2 numbered, fixed to the floor, reference marks, clean
2. `docs/tracks/track2/` - assembly instructions, layout diagram, photo
3. Rule definitions agreed (touch, cross, deviation, hysteresis)
4. Extraction script -> `track.yaml`, with validation
5. Penalty engine -> `events.csv`, `laps.csv`
6. Report plot
7. Tests with fake trajectories where the answer is known

---

## Open questions

- [ ] What counts as touch and cross - which tape edge?
- [ ] How is centre-line deviation scored?
- [ ] Lap score = sum, worst, or mean?
- [ ] Where is the start/finish line?
- [ ] Tape width, piece size and number of pieces
- [ ] Which floor-safe tape to use for fixing
