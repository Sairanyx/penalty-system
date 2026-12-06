# Pipeline

Each box is explained in `pipeline_explained.md`.

```mermaid
flowchart TB
    subgraph ONCE["Done once, before the runs"]
        direction TB
        SETUP["<b>A. Camera setup</b><br/>4 Reolink cameras, RTSP network<br/>→ capture.yaml, .env"]
        SETUP --> TVID["<b>B. Training videos</b><br/>ffmpeg, OpenCV<br/>→ jpg frames"]
        TVID --> ANNOT["<b>C. Annotate the car</b><br/>Roboflow<br/>→ labelled dataset"]
        ANNOT --> TRAIN["<b>D. Train YOLO26s</b><br/>Roboflow, Ultralytics<br/>→ models/weights.pt"]
        SETUP --> LENS["<b>E. Lens calibration</b><br/>OpenCV, ChArUco board<br/>→ camN_lens.yaml"]
        LENS --> POSE["<b>F. Camera position</b><br/>OpenCV solvePnP, 13 floor points<br/>→ camN_pose.yaml"]
        POSE --> EMPTY["<b>G. Empty track video</b><br/>ffmpeg<br/>→ cam1..4.mp4"]
        EMPTY --> TRACK["<b>H. Track map making</b><br/>OpenCV colour masks, top view<br/>→ track.yaml"]
    end

    subgraph RUN["Every run"]
        direction TB
        REC["<b>1. Record</b><br/>ffmpeg, 4 cameras at once<br/>→ cam1..4.mp4, session.yaml"] --> FLASH["<b>2. Flash sync</b><br/>OpenCV brightness jump<br/>→ flash_ms in session.yaml"]
        FLASH --> DET["<b>3. Detect car</b><br/>YOLO26s, PyTorch, GPU<br/>→ detections/camN.csv, pixels"]
        DET --> WORLD["<b>4. Pixels to metres</b><br/>OpenCV, NumPy, calibration<br/>→ world/camN.csv, metres"]
        WORLD --> FUSE["<b>5. Fuse cameras</b><br/>40 ms grid, majority vote, laps<br/>Matplotlib for the picture<br/>→ fused.csv, fused_check.png,<br/>fused_laps.png, also per lap"]
        FUSE --> PEN["<b>6. Penalties</b><br/>Shapely, Matplotlib<br/>→ penalty.csv, events.csv,<br/>score.txt, track_events.png,<br/>track_cars.png, also per lap"]
        LIVE["<b>Live, while recording</b><br/>every 2nd frame, own flash<br/>steps 3 to 6 right away<br/>→ live lap maps, live/positions_live.csv"]
        REC --> LIVE
    end

    TRAIN --> DET
    POSE --> WORLD
    TRACK --> PEN
```

## Commands

The easy way, everything in one go:

| What | Command |
|---|---|
| The app: record, live, results | `uv run python scripts/app/app.py`, then open http://127.0.0.1:7860 |
| Record and run all steps | `uv run python scripts/run_all.py --name demo --notes "3 laps"` |
| All steps on a recorded session | `uv run python scripts/run_all.py --session 2026-11-17_s01_demo` (add `--from 4` to redo only fuse, pictures and penalties) |
| Live lap maps from a recording | `uv run python scripts/live/live.py --session 2026-11-17_s01_demo` |

Old results are never overwritten, they are kept as `<session>_old_<date>_<time>` (add `--overwrite` to replace them).

`--from` uses the step numbers `run_all.py` prints: 1 record and flash, 2 detect, 3 pixels to metres, 4 fuse, 5 fuse pictures, 6 penalties.

Step by step, use the session name `run.py` prints, here `2026-11-17_s01_demo`.

| Step | Command | Output |
|---|---|---|
| 1, 2. Record and flash, check window | `uv run python scripts/capture/run.py --name demo --notes "demo" --duration 60` | `data/raw/2026-11-17_s01_demo/` |
| 1, 2. Record and flash, no window | `uv run python scripts/capture/run.py --name demo --notes "demo" --duration 60 --yes` | `data/raw/2026-11-17_s01_demo/` |
| 3. Detect | `uv run python scripts/detection/detect_car.py --session 2026-11-17_s01_demo` | `detections/` |
| 4. Pixels to metres | `uv run python scripts/fusion/detections_to_world.py --session 2026-11-17_s01_demo` | `world/` |
| 5. Fuse | `uv run python scripts/fusion/fuse_session.py --session 2026-11-17_s01_demo` | `fused.csv`, `laps/lapN/fused.csv` |
| 5. Fuse picture | `uv run python scripts/fusion/plot_fused.py --session 2026-11-17_s01_demo` | `fused_check.png`, `fused_laps.png`, `laps/lapN/fused_check.png` |
| 6. Penalties | `uv run python scripts/penalties/score_session.py --session 2026-11-17_s01_demo` | `penalties/`: `penalty.csv`, `events.csv`, `score.txt`, `track_events.png`, `track_events_laps.png`, `track_cars.png`, and per lap in `laps/lapN/` |

Note: only one of the two record commands is needed. In the check window, `y` or `Enter` accepts, `1` to `4` redoes a camera, `p` plays the videos and `x` quits. The flash can also be checked later in the same window with `uv run python scripts/capture/run.py --session 2026-11-17_s01_demo --from verify`.

## Done once

Only needed again when a camera moves or the track is rebuilt. Details in [docs/calibration](../calibration/).

| Step | Command | Output |
|---|---|---|
| E. Lens | `uv run python scripts/calibration/calibrate_lens.py --cam cam1 --video data/raw/<session>/cam1.mp4` | `configs/calibration/cam1_lens.yaml` |
| F. Camera position | `uv run python scripts/calibration/calibrate_pose.py` | `configs/calibration/camN_pose.yaml` |
| H. Track map | `uv run python scripts/track/make_track_map.py --session <empty track session>` | `configs/track.yaml` |
| Tile map | `uv run python scripts/track/make_tile_map.py` | `docs/calibration/tile_map*.pdf` |
