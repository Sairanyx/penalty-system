# Project plan - overview

**We are building a penalty system:** four cameras film an RC car on
Track 2, and the system decides where the car was at every moment and
whether that was legal - touching or crossing the orange boundary,
drifting from the white centre line.

- **Working demo first**, then we add things
- **Offline** - record first, process afterwards. Mistakes are fixed by
  re-running, and changing a rule re-scores everything in seconds.
- **Student project** - simple tools, only what we need

Each part has its own doc with options, how it works, libraries and
deliverables. This page is the map.

---

## 1. How it works

```mermaid
flowchart TD
    subgraph ONCE ["ONCE - setup, redone only if something moves"]
        TRACK["Track 2<br/>assembled, fixed, numbered"]
        CAL["2. Calibration<br/>pixels to metres<br/>per camera"]
        MAP["5. Track map<br/>orange and white tape<br/>as lines in metres"]
        TRACK --> MAP
        CAL --> MAP
    end

    subgraph SESSION ["EVERY SESSION - one command, Part 6"]
        CAM["1. Capture<br/>4 videos + sync event"]
        DET["3. Detect<br/>car in each frame<br/>pixels"]
        FUSE["4. Fuse<br/>4 cameras to 1 path<br/>metres"]
        PEN["5. Penalties<br/>path vs track map<br/>touch, cross, deviation"]
        CAM --> DET
        DET --> FUSE
        CAM -. sync offsets .-> FUSE
        FUSE --> PEN
    end

    CAL -.-> FUSE
    MAP -.-> PEN
    PEN --> OUT["6. Results<br/>events, lap scores,<br/>overlay video, accuracy"]

    style DET fill:#8b3a3a,color:#fff
```

Solid arrows = data every session. Dotted = set up once and reused.
Red = the only part that may use machine learning (later). Part 0, the
development environment, sits under everything.

In words:

**Once:**

- Track 2 is assembled and fixed (Part 5)
- Each camera is calibrated, so a pixel can be turned into metres (Part 2)
- The tape is turned into a track map in metres (Part 5)

**Every session:**

1. Cameras record video, with a sync event at start and end (Part 1)
2. The car is found in every frame of every camera (Part 3)
3. The four cameras' answers are combined into one path in metres (Part 4)
4. The path is compared with the track map and the rules give penalties (Part 5)
5. One command runs all of this, measures accuracy and makes the demo (Part 6)

Parts talk to each other through **files** (CSV, YAML), so each part can be
built and tested on its own - even with fake data before cameras arrive.

---

## 2. Parts and owners

| # | Part | Owner | Doc |
|---|------|-------|-----|
| 0 | Development environment | Eddie | [Part0_Environment.md](Part0_Environment.md) |
| 1 | Capture and data | TBD | [Part1_Capture.md](Part1_Capture.md) |
| 2 | Calibration | TBD | [Part2_Calibration.md](Part2_Calibration.md) |
| 3 | Detection | Claudia (+ Eddie helps) | [Part3_Detection.md](Part3_Detection.md) |
| 4 | Fusion and tracking | TBD | [Part4_Fusion.md](Part4_Fusion.md) |
| 5 | Track and penalty rules | TBD | [Part5_Track_Penalty.md](Part5_Track_Penalty.md) |
| 6 | Integration, evaluation, lead | Eddie | [Part6_Integration.md](Part6_Integration.md) |

Track 2 assembly and map: [tracks/track2/TRACK2.md](../tracks/track2/TRACK2.md)

Buddies (review each other's pull requests, cover when someone is away):
1 - 2, 3 - 6, 4 - 5.

---

## 3. Files between parts

| From | File | To |
|------|------|----|
| 1 Capture | `raw/<session>/cam1..4.mp4`, `session.yaml` (sync frames) | 3, 4 |
| 2 Calibration | `configs/cameras.yaml`, `pixel_to_world()` | 4, 5 (track map) |
| 3 Detection | `detections/cam1..4.csv` | 4 |
| 4 Fusion | `trajectory.csv` | 5 |
| 5 Track map | `configs/track.yaml` | 5 (penalty engine) |
| 5 Penalty engine | `events.csv`, `laps.csv` | 6 |

Changing a file format = pull request agreed with the part that reads it.

---

## 4. Build order

The pipeline runs detect -> fuse -> score, but we **build** in a different
order: the parts that do not need cameras first, detection as a simple
ArUco version, the trained model last.

| Milestone | What works | Needs |
|-----------|------------|-------|
| **Demo 0** | Fake path through fusion and penalties | No cameras |
| **Demo 1** | One real camera + ArUco marker -> real penalties | Parts 1, 2, 3 on one camera |
| **Demo 2** | All four cameras fused, accuracy in cm | Parts 1-5 |
| **Final** | Evaluation vs human judgement, overlay video, report | Everything |

What each part can do **before cameras arrive**:

| Part | Start now with |
|------|----------------|
| 0 | Environment, repo, CI |
| 1 | Storage, naming, checklists, ingest script (phone videos) |
| 2 | ChArUco board, floor markers, practise on a phone |
| 3 | ArUco on the car, tested with a phone |
| 4 | Fusion on a fake path with noise |
| 5 | Track 2 numbered and fixed, penalty engine on a fake track |
| 6 | Fake session test, task board |

---

## 5. Decided

- Penalty system only, working demo first, extras later
- Offline processing
- Track 2 stays assembled during the project, disassembled afterwards
- Raw video never in git, stored on external drive + cloud (Part 1)
- `main` protected, work through branches and pull requests
- uv + lockfile for the environment, Docker later for ML training (Part 0)
- CSV files between parts
- Penalties per event, not per frame (values in `configs/penalties.yaml`
  still to tune)

---

## 6. Open questions

Part-specific questions are at the end of each part's doc. Record answers
there, not only in chat.

**For Amin**

- [ ] **Can we put a marker (ArUco) on the car?** Decides the detection plan.
- [ ] Is a trained detection model expected, or is ArUco + good geometry enough?
- [ ] Annotations - image annotations, penalty event annotations, or both?
- [ ] What counts as a touch and a cross (which tape edge)?
- [ ] How should centre-line deviation be scored?
- [ ] Is AGPL licensing a problem (Ultralytics YOLO)?
- [ ] Car telemetry - expected? (see Extras)
- [ ] What is expected in the final report / presentation?

**Cameras**

- [ ] When installed, which model, resolution, fps, lens
- [ ] Manual exposure, focus, white balance possible?
- [ ] How slanted - angle from vertical?
- [ ] Can we use phones until then?

**Team**

- [ ] Owners for Parts 1, 2, 4, 5
- [ ] GitHub usernames for all six. Repo under a personal account or an organisation?
- [ ] Cloud storage location and quota
- [ ] Remeasure the car: length, body width, wheel-to-wheel width, height
      (rough values in `configs/penalties.yaml`)

---

## 7. Extras - after the demo

- **Trained detector** without a marker, compared against the marker (Part 3)
- **Triangulation and Kalman smoothing** (Part 4)
- **Car telemetry** - the Raspberry Pi 5 on one car could log steering and
  throttle by listening to the receiver signals (1100-1900 us pulses). The
  signal is ~6 V and the Pi takes 3.3 V, so it needs a voltage divider.
  Useful as a second data stream once the trajectory works.
- **Robustness** across lighting and speeds (Part 6)
