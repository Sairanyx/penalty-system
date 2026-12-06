<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo/tape_logo_dark_transparent.png">
    <img src="assets/logo/tape_logo_light.png" alt="TAPE penalty system" width="420">
  </picture>
</p>

<p align="center"><b>Scoring how an RC car drives from four ceiling cameras.</b></p>


TAPE watches an RC car on a taped track with four ceiling cameras and gives it a penalty every 40 ms: 0 on the centre line, rising as it gets closer to orange track bounds, up to 100 off the track. It finds the car in every frame with a YOLO model, turns the pixels into floor positions in metres with a calibrated camera model, fuses the four cameras, and scores each position against a map of the track. It works per lap and live while the car drives, and the penalty is meant as a reward signal for training autonomous cars.

## 1. Setup

<img src="docs/calibration/images/world_axes.png" alt="Calibrated top view of the track with the four camera positions" width="360" align="right">

- **Track:** foam mats (5.4 x 3.6 m) with orange tape along both edges and a white centre line. Every mat has a name, A1 to I5 ([tile map](docs/calibration/tile_map.pdf)).
- **Cameras:** 4 Reolink cameras on the ceiling, one above each corner, 2880 x 1616 at about 30 fps, recorded over RTSP. Each sees part of the track, together they see all of it.
- **Sync:** the cameras start at different moments, so every run starts with a light flash that all four see. All times count from that flash.
- **Computer:** one laptop with an NVIDIA GPU records and processes everything.

The picture shows all four cameras merged into one calibrated top view, 5 mm per pixel, with the world axes and the camera heights.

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
| Car detection (YOLO26s, Roboflow evaluation) | precision 1.00, recall 0.99 |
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
| `data/` | Recordings and results, not in git |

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
- Next: score the simulator-trained models of RL class cars on the real track, and join our positions and penalties with the car's own steering and throttle into training data ([docs/next_steps.md](docs/next_steps.md)).

## License

[AGPL-3.0](LICENSE), the license of the YOLO library and model this project builds on. The Rajdhani font in `assets/fonts/` is under the [SIL Open Font License](assets/fonts/OFL.txt).
