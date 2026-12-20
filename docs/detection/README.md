# Detection

## What it does

Detection reads frames from the four track camera videos and runs them through a YOLO26s model trained and evaluated in Roboflow. It writes one CSV per camera with a row for each frame where it detects the RC car. Each row contains the video timestamp, the center of the car's bounding box in pixels, the frame index, and the model's confidence score.

## How to run it

From the repository root, use the name of an existing recording session.

```bash
uv run python scripts/detection/detect_car.py --session 2026-11-20_s01_light1
```

The script uses [`models/weights.pt`](../../models/weights.pt) by default. Use `--weights <path>` for a different checkpoint or set `DATA_DIR` in `.env` if the recordings are stored elsewhere.

## In and out

| | Path or format |
| --- | --- |
| Input | `data/raw/<session>/cam1.mp4` through `cam4.mp4`, plus per-camera flash frame indices from `session.yaml` when available |
| Output | `data/processed/<session>/detections/camN.csv`, one file per available camera |
| CSV columns | `time_ms` (video timestamp in milliseconds), `x` and `y` (box center in pixels), `frame` (zero-based frame index), `confidence` (YOLO score) |

## How it works and why

The [frame sampler](../../scripts/detection/gather_dataset_frames.py) collects up to 25 frames per camera per session from four Track 2 scenarios (center driving, drifting, boundary contact, and off-track driving). We drew bounding boxes around the car in Roboflow and used the bright-light dataset to train YOLO26s.

The [detection script](../../scripts/detection/detect_car.py) runs the available cameras in parallel at inference size 512. Each camera starts at its sync flash, or at frame zero if no flash index is available. The script saves only the highest-confidence box per frame. Frames without a detection have no CSV row.

## Results

| Measure on the validation images | Value |
| --- | ---: |
| Precision | 1.00 |
| Recall | 0.99 |
| mAP50 | 0.994 |
| mAP50-95 | 0.840 |

![Training curves of the YOLO26s model](images/training_curve.png)

*Left, the score on the validation images. Right, the box loss. The best weights come from epoch 230: after that the training loss keeps falling, but the validation score no longer improves.*

| Training setting | Value |
| --- | --- |
| Where | Roboflow, with Ultralytics 8.4.55 |
| Start weights | `yolo26s.pt`, pretrained |
| Classes | 1, the car |
| Image size, batch | 512, 32 |
| Epochs | up to 300, stops after 90 without improvement |
| Augmentations | mosaic, left-right flip, colour (HSV), shift, scale, random erasing |

The numbers, the settings and the curves are read from the model file itself, `models/weights.pt`.

## Limitations and next

The training footage was recorded under bright lighting. The lighting tests summarize confidence on saved detections. To measure missed cars and false detections by lighting level, evaluate the model on labeled frames from each condition.

## First approach: an ArUco marker

We first tried reading an ArUco marker (ID 0) from the car's roof. We scanned extracted frames, inspected crops, checked sharper and near-stationary frames, and tried different marker dictionaries and corner refinement settings. The roof marker was too small in the footage to decode reliably frame by frame, so we switched to detecting the car itself with YOLO.

## Lighting tests

We ran the same detector on six lighting levels across four cameras. In the darkest session, the room lights were off and the track was lit by cloudy daylight.

| Condition | Mean confidence | Detections below 0.60 |
| --- | ---: | ---: |
| Level 1 (brightest) | 0.908 | 0.8% |
| Levels 2–5 | 0.901–0.906 | 1.0–1.4% |
| Level 6 (room lights off) | 0.888 | 1.5% |

See the [full lighting results](light_tests/results.md) for per-camera tables, the confidence plot, and annotated frames.
