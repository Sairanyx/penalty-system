## Done once

**A. Camera setup:** 4 Reolink cameras on the ceiling, 2880 x 1616, 30 fps, on the network over RTSP. Settings in `capture.yaml`, password in `.env`.

**B. Training videos:** normal recordings cut into jpg frames.

**C. Annotate:** a box drawn around the car on the frames, in Roboflow.

**D. Train YOLO:** YOLO26s trained on our frames in Roboflow. Precision 1.00, recall 0.99. Saved as `models/weights.pt`.

**E. Lens calibration:** a ChArUco board filmed by each camera. OpenCV measures how the lens bends the picture. Once per camera.

**F. Camera position:** the board laid on 13 floor spots measured with a tape. OpenCV works out where each camera hangs and looks. Cameras agree within a few cm. Limitation: moving the board by hand is slow, redone when a camera moves.

**G. Empty track video:** a few seconds with no car so the whole tape is visible.

**H. Track map:** each camera turned into a top view in metres, the orange and white tape found by colour, the cameras merged. Saved as `track.yaml`. Redone only when the track is rebuilt.

## Every run

**1. Record:** ffmpeg saves all 4 cameras at once, full quality, no re-encoding.

**2. Flash sync:** lights off and on at the start. OpenCV finds that frame in every camera. Time is then counted from the flash, because the cameras start at different moments. When a camera sees two light jumps, it takes the one that happened at the same moment as in the other cameras.

**3. Detect:** YOLO finds the car in every frame from the flash on, on the GPU, 4 cameras at the same time, 16 frames at once. Gives the car centre in pixels.

**4. Pixels to metres:** with the calibration, a line from the camera through the pixel to the car height. Same floor coordinates for all cameras.

**5. Fuse:** every 40 ms the cameras vote. One far off is dropped, the rest averaged. Not seen: `unknown`. Laps counted at the start line. Output: `fused.csv` with one position every 40 ms, and `fused_check.png`, the path drawn on the track map with Matplotlib, coloured by how much the cameras agreed.

**6. Penalties:** distance to the white line and the tape.

| Where | Penalty |
|---|---|
| on the line | 0 |
| drifting | 0 to 40 |
| near wheel on tape | 50 |
| near wheel past tape | 65 |
| other wheel on tape | 75 |
| off the track | 100 |

Outputs: a penalty every 40 ms, a list of tape touches, a score, a coloured map and a map with the car drawn to scale, for the whole run and for every lap. Each touch is numbered on the maps and says on which floor tile it started, like `G2`. The floor tiles are drawn faintly behind every map.

## Running it

**One command:** `run_all.py` runs steps 1 to 6 in a row, with progress bars and the time of every step. It counts its own steps a bit differently: 1 record and flash, 2 detect, 3 pixels to metres, 4 fuse, 5 fuse pictures, 6 penalties.

**App:** buttons to record, run, see the results and download them, and to watch the cameras. See `docs/app_and_live/README.md`.

**Live:** while recording, live reads every 2nd frame of the videos being written, finds the flash itself and runs steps 3 to 6 right away. One map per lap grows a few seconds behind the car. After Stop the normal pipeline runs for the exact results. See `docs/app_and_live/README.md`.

## Next

- Proof of accuracy: the car on known floor spots, and a person counting tape touches
- Cloud storage like S3 or Cloudflare R2, so the whole team can upload, download and sync sessions
- Using it to score reinforcement learning cars, see `docs/next_steps.md`
