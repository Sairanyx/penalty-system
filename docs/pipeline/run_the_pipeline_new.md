# Run the pipeline, new

## The pipeline

```mermaid
flowchart TB
    subgraph ONCE["Done once, before the runs"]
        direction TB
        TRAIN["YOLO training<br/>Roboflow annotations"]
        LENS["Lens calibration<br/>ChArUco board"] --> POSE["Camera position<br/>board on floor points"]
        TRACK["Track map<br/>orange tape, white line"]
    end

    subgraph RUN["Every run"]
        direction TB
        REC["1. Record<br/>4 cameras, ffmpeg"] --> FLASH["2. Flash sync<br/>OpenCV"]
        FLASH --> DET["3. Detect car<br/>YOLO26s on GPU"]
        DET --> WORLD["4. Pixels to metres<br/>camera calibration"]
        WORLD --> FUSE["5. Fuse cameras<br/>40 ms grid, majority vote, laps"]
        FUSE --> PEN["6. Penalties<br/>0 to 100 every 40 ms"]
        PEN --> OUT["penalty.csv, events.csv<br/>score.txt, track_events.png"]
    end

    TRAIN --> DET
    POSE --> WORLD
    TRACK --> PEN
```

## How it works

- **Record:** 4 Reolink ceiling cameras, 2880 x 1616, 30 fps. `ffmpeg` copies each stream to a file without re-encoding, so full quality and almost no CPU.
- **Flash sync:** the room lights go off and on once at the start. OpenCV finds the frame where the picture suddenly gets brighter, in every camera. Time is then `time - flash`, because the cameras start at different moments and have a changing frame rate.
- **Detect:** YOLO26s from Ultralytics (about 10 M parameters, one class `car`), run with PyTorch on the GPU. Gives the centre of the car box in pixels, every frame.
- **Training:** frames from our recordings annotated with boxes in Roboflow, then trained on Roboflow from the pretrained `yolo26s.pt`, 512 px images, up to 300 epochs. On the validation images: precision 1.00, recall 0.99, mAP50 0.99, mAP50-95 0.84. The model is `models/weights.pt`.
- **Calibration:** OpenCV with a ChArUco board. The lens calibration removes the bending of the lens. The camera position comes from the board laid on floor points measured with a tape. The cameras agree within a few cm.
- **Pixels to metres:** a ray from the camera through the pixel, hitting the height of the middle of the car (3.5 cm). Now all cameras use the same floor coordinates in metres.
- **Track map:** made once from an empty track recording. Every camera picture is turned into a top view in metres, OpenCV colour masks find the orange tape and the white line, the 4 cameras are merged. Saved in `configs/track.yaml`.
- **Fuse:** every 40 ms the cameras that saw the car vote. If most agree within 10 cm, the one far away is dropped, the rest is averaged. Nobody saw the car: `unknown`, never guessed. Crossing the start line counts laps.
- **Penalties:** distance to the white line and to the tape (Shapely). Drift costs 0 to 40, growing fast near the tape. Wheel on the tape 50, past it 65, other wheel on it 75, off the track 100. Touches close together are one event.
- **Why per 40 ms:** the penalty is a reward signal for training an autonomous car from recorded runs.
- **Tools:** Python with `uv`, NumPy, OpenCV, Roboflow, Ultralytics YOLO, PyTorch, Shapely, Matplotlib, YAML configs, `.env` for the data folder and password, `unittest`.


## Start

Set the session name once, every command below uses it:

```
S=2026-11-16_s02_livecheck
```

## The normal run

```
uv run python scripts/capture/run.py --notes "5 laps touching the tape" --duration 60
uv run python scripts/detection/detect_car.py --session $S
uv run python scripts/fusion/detections_to_world.py --session $S
uv run python scripts/fusion/fuse_session.py --session $S
uv run python scripts/fusion/plot_fused.py --session $S
uv run python scripts/penalties/score_session.py --session $S
```

`run.py` prints the session name at the end. Set `S` to it before the next command.

Flash the lights right after `run.py` starts recording, wait 5 s, then drive.

## 1. Record and find the flash: run.py

Records all 4 cameras, finds the flash, shows it to confirm, saves it in `session.yaml`.

| Command | What it does |
|---|---|
| `uv run python scripts/capture/run.py --notes "5 laps" --duration 60` | Record 60 s, then flash and confirm |
| `uv run python scripts/capture/run.py --notes "5 laps"` | Record until you press Enter |
| `uv run python scripts/capture/run.py --session $S` | No recording, only the flash for an existing session |
| `uv run python scripts/capture/run.py --import /path/to/videos` | No cameras, make a new session from video files |

Options:

| Option | What it does |
|---|---|
| `--notes "text"` | What was recorded, saved in `session.yaml` |
| `--duration 60` | Stop after 60 s. Without it, press Enter to stop |
| `--name touch` | Folder becomes `<date>_sNN_touch` |
| `--folder test_3` | Folder is exactly `test_3` |
| `--cams cam1 cam2` | Record only these cameras |
| `--yes` | Skip the confirm window when all flashes are sure |
| `--manual` | Pick every flash frame by hand |
| `--mode torch` or `--mode lights` | Kind of flash, default `lights` |
| `--window 20` | Search the flash in the first 20 s only, default 90 |
| `--from verify` | With `--session`: check the saved flash frames again |
| `--from extract` | With `--session`: only cut jpg frames |
| `--extract` | Also cut jpg frames into `data/processed/$S/training/all/`, only needed for annotation |
| `--fps 10`, `--fmt jpg`, `--skip-after 2` | Settings for the jpg frames |
| `--overwrite` | Write jpg frames again even if they exist |

When the flash is unsure, it asks in the terminal: a number picks a candidate, `m` opens the manual window, `s` skips the camera, `q` aborts.

Manual window keys: `1` to `4` camera, `a` / `d` one frame, `s` / `w` ten frames, `n` / `p` next or previous candidate, `f` mark the flash, `Enter` confirm, `x` cancel.

Confirm window keys: `y` or `Enter` accept, `1` to `4` redo that camera, `e` edit all, `p` playback, `x` quit.

Output: `data/raw/$S/cam1..4.mp4` and `session.yaml`. Takes the recording time plus about 30 s.

## 2 to 5. The rest of the pipeline

| Step | Command | Output in `data/processed/$S/` | Time for 1 min |
|---|---|---|---|
| Detect the car | `uv run python scripts/detection/detect_car.py --session $S` | `detections/cam1..4.csv` | about 70 s |
| Pixels to metres | `uv run python scripts/fusion/detections_to_world.py --session $S` | `world/cam1..4.csv` | under 1 s |
| Fuse the cameras | `uv run python scripts/fusion/fuse_session.py --session $S` | `fused.csv` | under 1 s |
| Draw the path | `uv run python scripts/fusion/plot_fused.py --session $S` | `fused_check.png` | under 1 s |
| Penalties | `uv run python scripts/penalties/score_session.py --session $S` | `penalties/penalty.csv`, `events.csv`, `score.txt`, `track_events.png` | under 1 s |

`detect_car.py` also takes `--weights path/to/weights.pt` for another YOLO model, default `models/weights.pt`.

## Look at the results

```
xdg-open data/processed/$S/fused_check.png
xdg-open data/processed/$S/penalties/track_events.png
cat data/processed/$S/penalties/score.txt
```

## Other tools

| Command | What it does |
|---|---|
| `uv run python scripts/capture/record.py --notes "5 laps" --duration 60` | Old way to record, still works. Also `--name`, `--cams`, `--dry-run` |
| `uv run python scripts/capture/find_flash.py --session $S` | Old way to find the flash, still works. Also `--window`, `--mode` |
| `uv run python scripts/capture/find_flash.py --session $S --set cam1=307 cam2=306 cam3=303 cam4=296` | Set the flash frames by hand |
| `uv run python scripts/capture/view_frames.py --session $S --frame 300` | Same frame number in all 4 cameras. Keys `a` / `d`, `s` / `w`, `x` |
| `uv run python scripts/capture/playback.py --session $S` | Play all 4 videos in sync |
| `uv run python scripts/data_preparation/vid_to_photos.py --session $S` | Cut jpg frames into `data/processed/$S/training/all/`. Also `--fps`, `--format`, `--no-align`, `--overwrite` |
| `uv run python -m unittest discover tests` | Run all tests, 12 should pass |

## Once only, when a camera moved

| Command | Output |
|---|---|
| `uv run python scripts/calibration/detect_board.py --video <file or camera url>` | Check that the board is seen |
| `uv run python scripts/calibration/calibrate_lens.py --cam cam1 --video <board videos>` | `configs/calibration/cam1_lens.yaml` |
| `uv run python scripts/calibration/calibrate_pose.py` | `configs/calibration/camN_pose.yaml` for all cameras |
| `uv run python scripts/track/make_track_map.py --session <empty track session>` | `configs/track.yaml` |

## Settings

| File | What |
|---|---|
| `.env` | `CAMERA_PASSWORD`, and `DATA_DIR` for the data folder. With `DATA_DIR` off, the data is in `penalty-system/data/` |
| `configs/capture.yaml` | Cameras, flash search, jpg frames |
| `configs/laps.yaml` | Start line |
| `configs/penalties.yaml` | Penalty values and car size |
| `configs/track.yaml` | Track map |
| `configs/calibration/` | Lens and position of every camera |
