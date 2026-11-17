# Lens calibration (step E)

Every lens bends the picture a bit. This measures how much, once per camera, with the ChArUco board (defined in `configs/markers.yaml`).

## 1. Record the board

Load the camera password once per terminal:

```bash
set -a; source .env; set +a
```

Live preview of the camera, in a second terminal (cam1 is .101, cam2 .102, cam3 .103, cam4 .104):

```bash
ffplay -rtsp_transport tcp -x 960 -y 540 "rtsp://admin:$CAMERA_PASSWORD@192.168.1.101:554/h264Preview_01_sub"
```

Record about 2 minutes, press Enter to stop:

```bash
uv run python scripts/capture/record.py --cams cam1 --name calib_cam1
```

Moving the board:

- Cover the whole picture in 3 rows (far, middle, close) of 3 stops (left, middle, right).
- At each stop: 2 s still, then tilt about 30 degrees one or two ways.
- Extra time in the 4 corners of the picture.
- Move slowly, hold it by the edges, avoid glare. No flash needed.

## 2. Check

```bash
uv run python scripts/calibration/detect_board.py --video data/raw/<session>/cam1.mp4
```

Pause near the end with space. The dots must cover the whole picture, the corners most. A corner empty: record again.

## 3. Calculate

```bash
uv run python scripts/calibration/calibrate_lens.py --cam cam1 --video data/raw/<session>/cam1.mp4
```

Looks at every 10th frame, keeps up to 60 frames with at least 20 corners, and solves the lens with OpenCV `calibrateCamera`.

Output: `configs/calibration/cam1_lens.yaml` with the camera matrix (focal length, image centre) and the distortion.

## Results

| Camera | Error |
|---|---|
| cam1 | 0.64 px |
| cam2 | 1.14 px |
| cam3 | 0.75 px |
| cam4 | 1.10 px |

The error is how far the board corners land from where the lens model puts them. About 1 px is good.

## Redo when

- Resolution, zoom or focus changes, or the camera is swapped.
- Not when the camera only moves: then only the camera position (step F) is redone.
