# Lens calibration: recording the board

One video per camera with the ChArUco board, then a check that the board was found everywhere.
Run everything from the repo root. Videos go to the external drive (`DATA_DIR` in `.env`).

## Once per terminal

```bash
CAM_PW='<password>'
DRIVE=/run/media/sairanyx/E476-F3F3/data    # your DATA_DIR + /data
```

## Per camera

| Camera | IP |
|--------|----|
| cam1 | 192.168.1.101 |
| cam2 | 192.168.1.102 |
| cam3 | 192.168.1.103 |
| cam4 | 192.168.1.104 |

**1. Preview** (second terminal, keep it open while recording)

```bash
ffplay -rtsp_transport tcp -x 960 -y 540 "rtsp://admin:$CAM_PW@192.168.1.101:554/h264Preview_01_sub"
```

**2. Record**

```bash
uv run python scripts/capture/record.py --cams cam1 --name calib_cam1
```

Wait for `RECORDING`, move the board for about 2 minutes, press **Enter**.
It prints the session name, e.g. `2026-10-19_s01_calib_cam1`.

**3. Check**

```bash
uv run python scripts/calibration/detect_board.py --video $DRIVE/raw/2026-10-19_s01_calib_cam1/cam1.mp4
```

Pause near the end (space). Orange dots must cover the whole image, the 4 corners most.
A corner empty: record again and spend more time there.

Then the same for cam2, cam3, cam4 (change the IP, `--cams`, `--name` and the video path).

## Moving the board

Not every pixel. Cover every region of the image, mix the angles.

```
row 1  far (top of image)       left -> middle -> right
row 2  middle                   right -> middle -> left
row 3  close (bottom of image)  left -> middle -> right
```

- At each of the 9 stops: 2 s still facing the camera, then one or two tilts of about 30 degrees.
- Extra time on the 4 corners. Near the edges the board may go partly out of the image.
- Far away: hold the board higher and tip it back towards the camera.
- Hold it by the edges, avoid glare, move slowly. 20 to 30 positions is enough.
- No lights flash needed.

## Do not change after calibrating

- Resolution, zoom or focus: the lens calibration becomes invalid.
- Camera position or angle: only the pose calibration (step B) needs redoing.
