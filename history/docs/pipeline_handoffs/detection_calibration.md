# Detection to calibration

What we need from detection and why.

This is just some idea pipeline to get the idea:

```
data/raw/<session>/camN.mp4  ->  detect_car.py  ->  data/processed/<session>/detections/camN.csv
```

## What to do

Write `scripts/detection/detect_car.py`. It runs the model `models/weights.pt` on the 4 videos of one session and saves one CSV per camera. You can do it with the file name under, the centre one you used for training.

```
uv run python scripts/detection/detect_car.py --session 2026-10-13_s01_track2_centre
```

## Where

The data is on the shared drive, same folder names as here.

```
data/raw/<session>/cam1.mp4 ... cam4.mp4                  (input)
data/processed/<session>/detections/cam1.csv ... cam4.csv (output)
```

`<session>` is the recording folder name, for example `2026-10-13_s01_track2_centre`.

## Columns

```
time_ms,x,y,frame,confidence
0.0,1432.5,806.2,0,0.91
39.0,1440.1,809.8,1,0.89
```

| Column | What | Why we need it |
|---|---|---|
| `time_ms` | time of the frame, `cap.get(cv2.CAP_PROP_POS_MSEC)` | fusion uses it to match the 4 cameras at the same moment |
| `x`, `y` | centre of the car box in pixels | calibration turns this pixel into metres on the floor |
| `frame` | frame number, 0 is the first frame | to find the frame again when checking by eye and also I think its nice to have |
| `confidence` | model confidence 0 to 1 | fusion can trust sure detections more |

## More info and why

- **Use `time_ms`, not `frame / 30`.** The cameras skip frames over the network. The timestamp is always right.
- **Pixels of the original video, 2880 x 1616.** Calibration was made at this size. With ultralytics `boxes.xywh` already gives original pixels, even with `imgsz=512`.
- **Box centre, not a corner.** Calibration places the point at half the car height, which matches the centre.
- **One row per frame, the box with the highest confidence.** There is only one car.
- **No car in a frame means no row.** Fusion then knows that camera did not see it.
- **Every frame of the video, from frame 0.** The flash is somewhere in the video and fusion needs the time around it.

## Check

`scripts/detection/detect_car_generated_demo.py` in the repo already works and can be used to compare, its generated as I needed CSV for Shahana to give and for me to test, you can write it better slowly yourself I think but you can compare if needed. There's some csv's already on the one drive so check it in the processed under detections folder. Your CSV should give almost the same numbers.
