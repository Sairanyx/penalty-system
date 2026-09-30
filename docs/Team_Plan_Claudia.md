# ID24 Penalty System — Team Plan (v1)

Project: Autonomous Navigation Penalty System Using Computer Vision
Contact: Amin Majd
Based on: Edward's draft (Parts 0–6) + our own working-through of the pipeline, merged and scoped down.

---

## 1. The pipeline, in order

This is the actual sequence of steps, once per frame unless marked "once, before the loop."

```
ONCE, BEFORE ANY DRIVING (setup):
  1. Calibrate each camera        -> pixel_to_world() per camera
  2. Detect the track (empty track, no car), per camera
  3. Convert each camera's track points to real-world coords, merge into ONE saved_track_map

EVERY FRAME, WHILE DRIVING:
  4. Detect the car in each camera that currently sees it -> pixel position (+ heading)
  5. Convert each detection to real-world coords (pixel_to_world)
  6. If more than one camera sees the car this frame -> merge (average) their positions
  7. Compare merged car position to saved_track_map -> distance to nearest point
  8. From that one distance number:
       a. graded penalty (continuous, scales with distance)
       b. touch/cross check (distance >= half-width?)
  9. Feed touch/cross into hysteresis -> group consecutive touching frames into ONE event,
     not one penalty per frame
 10. Output: graded penalty stream + events.csv (start, end, type)
```

**Why "detect the track once" works even with 4 cameras seeing different sections:** each camera is
permanently fixed, so whatever part of the track it can see, it will always see — a camera's own
detected+calibrated points get saved once and reused every frame after that. Once every camera's
points are converted into the same real-world coordinate system (via calibration), which camera a
point came from stops mattering — they just get combined into one shared map. This breaks only if a
camera physically moves after calibration.

**Why the penalty isn't just touch/not-touch:** the same distance number drives two things at once —
a continuous graded penalty (rewards centered driving, not just "technically legal" driving) and a
threshold check for touch/cross events. Both matter; neither replaces the other.

---

## 2. What we're keeping from Edward's draft (technically solid, worth doing)

| Part | What | Why keep it |
|---|---|---|
| Calibration | Split into "camera's own lens distortion" (checkerboard) + "camera's position relative to a shared point" (floor markers) | Same thing we worked out ourselves, just with correct names (intrinsics/extrinsics) |
| Calibration | Marker at known **height** (roof of car), not just floor | A slanted camera sees the car's roof, not its floor position — ignoring this adds real error (their table: up to 21cm off at steep angles) |
| Track | Extract the track shape from camera + colour threshold, not just tape-measure by hand | Accurate, repeatable, and we're already doing colour thresholding anyway |
| Detection | ArUco marker on the car for the first working version | No training needed, accurate, gives heading for free, and its detections can auto-generate labels for training YOLO later (see below) |
| Detection | Use ArUco's automatic detections as labels to train YOLO | Saves a huge amount of manual annotation work — this is how we get YOLO without hand-labelling hundreds of frames ourselves |
| Penalty | Touch / cross / graded deviation as separate but related measures | Matches what we built — one distance number, used two ways |
| Penalty | Hysteresis (group a run of touching frames into one event) | Stops one wobble at the boundary from being counted as 10+ separate penalties |
| Penalty | Build and test the penalty engine before real cameras exist | Genuine progress with zero hardware — test the math on a made-up path first |
| File structure | One file per pipeline stage (`detect_car.py`, `penalty.py`, etc.), not one shared file | Avoids constant merge conflicts between 6 people |
| `uv` | Locks everyone to the same Python + library versions | Prevents "works on my machine" problems, minimal setup cost |

---

## 3. What we're cutting or postponing (overkill for our timeline right now)

| Part | What | Why cut/postpone |
|---|---|---|
| Docker | Packaging the whole environment | Only matters for GPU model training later; not needed to start |
| GitHub Actions (CI) | Auto-running tests on every submission | Nice hygiene, zero effect on whether the system works. We just run our own code locally and check it ourselves before merging |
| Kalman/RTS smoothing | Smoothing the car's path over time | Their own doc says "no smoothing in the demo" — agrees with us. Add later if raw data is too jittery |
| Full triangulation | 3D geometry combining camera rays | Simple averaging of multiple cameras' positions is enough for a first working version |
| Training a marker-free YOLO vs. comparing it to ArUco as a formal experiment | Second model, benchmarking step | We train ONE model (YOLO), using ArUco-generated labels. No comparison study unless we have spare time at the very end |
| 6 fully separate ownership roles | One person each for capture/calib/detection/fusion/track/integration | Realistically 2–3 people are doing the deep work. Roles should merge, not split further |

---

## 4. Terms explained (so nobody has to nod along)

- **uv** — installs Python + libraries so everyone has identical versions. Setup tool, not code we write.
- **Docker** — packages code + its environment so it runs identically anywhere. Only relevant for training later.
- **GitHub Actions** — a robot that auto-runs tests on every code submission. Skipped — we test locally ourselves.
- **Hysteresis** — code that remembers "was I already in a touch event?" across frames, so a wobble at the
  boundary counts as one event, not many. Sits right after the touch/cross check, before writing output.
- **ArUco marker** — a printed black-and-white pattern. One version goes ON THE CAR (tells us where the
  car is + which way it's facing, every frame, no training needed). A separate, different set goes ON
  THE FLOOR, fixed, used once during calibration to line up multiple cameras to one shared coordinate
  system. Different marker, different job, both same underlying tech.
- **Calibration** — turns a camera's raw pixel position into a real-world position (metres). Two parts:
  the camera's own lens distortion (fixed with a checkerboard), and where the camera sits relative to a
  shared point (fixed with the floor markers).
- **MVP** — the smallest version of the system that actually works end-to-end, before adding anything
  extra. Not "the best version" — just "a real, working one."

---

## 5. Open questions for Amin (some already asked, some new)

- Will our system be used downstream (e.g. as a reward signal for the autonomous car's RL)? If so, does
  that system's car and track look like ours, or different?
- Is a trained detector (YOLO) explicitly expected, or is ArUco-based detection with geometry enough?
- What exactly counts as "touch" vs "cross" — which edge of the tape, and by how much?
- Is corner-cutting (skipping across a bend rather than following it) something we need to detect, or
  is basic proximity-to-boundary sufficient for this stage?
- Are we expected to generalise beyond our specific track's tape colours/layout, or is that future work?

---

## 6. Proposed roles for today (merged, not 6-way split)

- **Detection + calibration** — get ArUco working on the phone footage, stub out `pixel_to_world()` for
  now, wire up the auto-labelling script
- **Track + penalty engine** — build `penalty.py` and test it against a made-up fake path first; define
  touch/cross/half-width rules as a team decision
- **Capture + integration** — own `run.py`, the file/folder structure, camera setup once hardware
  arrives, and keeping the group's weekly worklogs current

Whoever isn't deep in the technical side yet can start on: the track's physical build/documentation,
the CVAT annotation setup, or drafting the open questions doc for Amin.

---

## 7. What we can start today, with zero hardware

1. Write `penalty.py` and test it on an invented fake car path — confirms the touch/cross/hysteresis
   logic works before any real data exists
2. Set up `uv` + the repo structure (one file per stage)
3. Stub `pixel_to_world()` as a placeholder (pass pixel numbers straight through) so the rest of the
   pipeline can be built and tested around it
4. Start working through the phone footage we already have with ArUco detection
