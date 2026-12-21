<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo/tape_logo_dark_transparent.png">
    <img src="assets/logo/tape_logo_light.png" alt="TAPE penalty system" width="420">
  </picture>
</p>

<p align="center"><b>Scoring how an RC car drives from four ceiling cameras.</b></p>

<p align="center">
  <a href="https://github.com/Sairanyx/penalty-system/actions/workflows/tests.yml"><img src="https://github.com/Sairanyx/penalty-system/actions/workflows/tests.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-blue" alt="License: AGPL-3.0"></a>
  <img src="https://img.shields.io/badge/python-3.12-blue" alt="Python 3.12">
  <img src="https://img.shields.io/badge/R%26D-Turku%20AMK-F38C5C" alt="R&D at Turku AMK">
  <img src="https://img.shields.io/badge/built%20at-AIS%20Lab%2C%20Turku-F38C5C" alt="Built at the AIS Lab, Turku">
</p>

<p align="center">
  <img src="docs/images/demo.gif" alt="One lap seen by the four cameras, and its penalty map filling in" width="900">
</p>

<p align="center"><i>One lap. Left: the four cameras with the car found by YOLO, everything outside the track is blacked out. Right: the same lap on the track map, green is clean driving and red is on or past the tape.</i></p>

TAPE watches an RC car on a taped track with four ceiling cameras and gives it a penalty every 40 ms: 0 on the centre line, rising as it gets closer to orange track bounds, up to 100 off the track. It finds the car in every frame with a YOLO model, turns the pixels into floor positions in metres with a calibrated camera model, fuses the four cameras, and scores each position against a map of the track. It works per lap and live while the car drives, and the penalty is meant as a reward signal for training autonomous cars.

## 1. Setup

<img src="docs/calibration/images/world_axes.png" alt="Calibrated top view of the track with the four camera positions" width="360" align="right">

- **Track:** foam mats (5.4 x 3.6 m) with orange tape along both edges and a white centre line. Every mat has a name, A1 to I5 ([tile map](docs/calibration/tile_map.pdf)).
- **Cameras:** 4 Reolink cameras on the ceiling, one above each corner, 2880 x 1616 at about 30 fps, recorded over RTSP. Each sees part of the track, together they see all of it.
- **Sync:** the cameras start at different moments, so every run starts with a light flash that all four see. All times count from that flash.
- **Computer:** one laptop with an NVIDIA GPU records and processes everything.

The picture shows all four cameras blended into one calibrated top view, 5 mm per pixel, with the world axes and the camera heights.

<br clear="right">

## 2. Method

```mermaid
flowchart LR
    R[Record<br/>4 cameras] --> F[Flash sync] --> D[Detect car<br/>YOLO26s] --> M[Pixels to metres<br/>calibration] --> U[Fuse cameras<br/>40 ms grid] --> P[Penalties<br/>per lap]
```

1. **Record** all four cameras at full quality, without re-encoding.
2. **Flash sync:** find the flash frame in every camera.
3. **Detect** the car in every frame with YOLO26s, trained on our own annotated frames.
4. **Pixels to metres:** each camera's lens and position are calibrated with a ChArUco board on 13 measured floor spots. A pixel becomes a ray from the camera to the car's height above the floor.
5. **Fuse:** every 40 ms the cameras vote. A camera far from the others is dropped, the rest averaged. Laps are counted at a start line.
6. **Penalties:** the distance to the centre line and to the tape gives the penalty. The results are a penalty every 40 ms, a numbered list of tape touches, a score, and maps for the whole run and every lap.

| Where the car is | Penalty |
|---|---|
| on the centre line | 0 |
| drifting towards the tape | 0 to 40 |
| a wheel on the tape | 50 to 75 |
| off the track | 100 |

Each step is explained in [docs/pipeline/pipeline_explained.md](docs/pipeline/pipeline_explained.md).

## 3. Results

<p align="center">
  <img src="docs/images/result_penalties.png" alt="Penalties of a whole run" width="330">
  <img src="docs/images/result_laps.png" alt="Penalties per lap" width="470">
</p>

*A test run with a deliberate infield cut and a drive out of view. Green is clean driving, red is on or past the tape. Every numbered circle is one tape touch, listed with its time, level, lap and floor tile.*

<p align="center">
  <img src="docs/images/result_cars.png" alt="The same run with the car drawn to scale" width="400">
</p>

*The same run with the car drawn to scale every 60 cm, coloured by its penalty. The car points in the direction of travel, which is worked out from the path and not measured.*

| Measure | Result |
|---|---|
| Car detection (YOLO26s, Roboflow evaluation) | precision 1.00, recall 0.99, mAP50 0.994 |
| Detection in the dark | mean confidence 0.89 with the room lights off, 0.91 in full light |
| Camera calibration | cameras agree within 1.3 cm on the calibration points |
| Fused position | median spread between cameras 6.5 to 7.2 cm |
| Coverage | a position in 90 to 100 % of all 40 ms steps |
| Speed | a 1 minute run is processed in about 30 s |
| Live against full pipeline | same laps, mean penalty 15.7 against 15.9 |

<p align="center">
  <img src="docs/images/result_live.png" alt="Live lap maps" width="800">
</p>

*The live map: one map per lap, drawn a few seconds behind the car while it drives.*

## 4. Usage

### Try it without the cameras

A short recording is included in `data/raw/demo`: four videos, 30 MB, two full laps, one touch of the tape and one drive off the track. You need [uv](https://docs.astral.sh/uv/). It takes about 30 s with an NVIDIA GPU and about 5 minutes on a laptop without one.

```bash
git clone https://github.com/Sairanyx/penalty-system.git
cd penalty-system
uv sync
uv run python scripts/run_all.py --session demo
```

The results are in `data/processed/demo/`. Look at these first:

| File | What it shows |
|---|---|
| `penalties/track_events.png` | the whole run, coloured by penalty, with the tape touches numbered |
| `penalties/track_cars.png` | the same run with the car drawn to scale |
| `penalties/events.csv` | every tape touch: time, level, lap and floor tile |
| `penalties/score.txt` | the score of the run |

Or do the same in the app, in the browser:

```bash
uv run python scripts/app/app.py
```

1. Open http://127.0.0.1:7860.
2. **Run** tab: pick the session `demo` and press **Run pipeline**.
3. **Results** tab: press **Refresh list** and pick `demo` to see the maps, the laps, the score and every tape touch.

### With the cameras

```bash
uv sync                                        # once
uv run python scripts/app/app.py               # the app: record, run, live, results
uv run python scripts/run_all.py --name demo   # or everything in one command
```

Copy `.env.example` to `.env` and set `CAMERA_PASSWORD` first. All commands: [docs/pipeline/run_the_pipeline_new.md](docs/pipeline/run_the_pipeline_new.md).

## 5. Repository

| Folder | What |
|---|---|
| `scripts/` | The commands, one folder per step, plus `run_all.py`, the app and live |
| `src/penalty_system/` | The code the scripts use |
| `configs/` | Cameras, calibration, track map, tiles, laps, penalty rules |
| `models/` | The YOLO model |
| `docs/` | One folder per part |
| `tests/` | Tests: `uv run python -m unittest discover tests` |
| `data/` | Recordings and results. Only the demo recording is in git |

## 6. Documentation

| Part | Doc |
|---|---|
| The whole pipeline, step by step | [docs/pipeline](docs/pipeline/pipeline_explained.md), [commands](docs/pipeline/run_the_pipeline_new.md) |
| Capture and flash sync | [docs/capture_and_preparation](docs/capture_and_preparation/README.md) |
| Training and detection | [docs/detection](docs/detection/README.md) |
| Calibration, track map and tiles | [docs/calibration](docs/calibration/) |
| Fusion | [docs/fusion](docs/fusion/README.md) |
| Penalties | [docs/penalties](docs/penalties/README.md) |
| App and live map | [docs/app_and_live](docs/app_and_live/README.md) |
| The physical track | [docs/tracks/track2](docs/tracks/track2/TRACK2.md) |

## 7. Limitations and future work

- Accuracy against known floor positions, and tape touches counted by a person, are still to be measured.
- The penalty assumes the car points along the track and does not use its heading.
- Next: score simulator-trained reinforcement learning models on the real track, and join our positions and penalties with the car's own steering and throttle into training data ([docs/next_steps.md](docs/next_steps.md)).

## Credits

Built as an R&D project at Turku University of Applied Sciences (Turku AMK), in the AIS Lab, autumn 2026. Supervisor: **Amin Majd**.

| Team | GitHub | Part |
|---|---|---|
| Sam (Semen) Kustikov | [@LadnoSam](https://github.com/LadnoSam) | Capture: recording and flash sync |
| Claudia Mofor | [@Claudy444](https://github.com/Claudy444) | Training and detection: annotation, YOLO |
| Eduard Rednic | [@Sairanyx](https://github.com/Sairanyx) | Team lead, calibration, track map, pixels to metres, integration |
| Shahana Patel | [@Shahana-patel](https://github.com/Shahana-patel) | Fusion: majority vote, laps |
| Hetvi Bavisiya | [@HETVIBAVISIYA](https://github.com/HETVIBAVISIYA) | Penalties: scoring, events |

## License

[AGPL-3.0](LICENSE), the license of the YOLO library and model this project builds on. The Rajdhani font in `assets/fonts/` is under the [SIL Open Font License](assets/fonts/OFL.txt).

---

Part of my portfolio. More projects and my studies: [journey-to-ai-robotics](https://github.com/Sairanyx/journey-to-ai-robotics)
