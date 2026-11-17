# Camera position (step F)

Where every camera hangs and where it looks, in metres. The board lies flat on the floor at measured spots, OpenCV `solvePnP` matches the board corners on the floor with the corners in the picture. Needs the lens calibration (step E).

## World coordinates

![World axes](images/world_axes.png)

- Origin O = corner A of placement p1. Metres, z up.
- +x across the track, towards the p7 side.
- +y along the track, towards the cam1 and cam2 end.

## Placements

![Board placements](images/board_placements.png)

![Placements p9 to p11](images/new_placements_p9_p11.jpg)

- 13 placements, p1 to p13. p9 to p13 were added at the seams between cameras.
- A camera sees the board best near the other end of the track, looking across.
- p12 is seen by no camera.

## Corners A and B

![Corners A and B seen by cam1](images/board_corners_AB_cam1.jpg)

- A and B are the two corners of the **whole plate** on one long edge, 0.84 m apart. The plate is 0.84 x 0.595 m, the pattern starts a small border inside it (`border` in `configs/floor_points.yaml`).
- A points to the cam1 and cam2 end. Every placement is turned like p1.

## Per placement

1. Lay the board, chalk "pN A" and "pN B" at the two corners.
2. Everyone off the mats, record 5 s. The name must be `floor_board_pN`, the script finds the videos by it:

```bash
uv run python scripts/capture/record.py --name floor_board_p4 --duration 5
```

3. Check the cameras near it:

```bash
uv run python scripts/calibration/detect_board.py --video data/raw/<session>/cam4.mp4
```

## Measuring

![Measuring example](images/measuring_example.png)

1. Chalk a point R about 3 m from O, roughly towards -y.
2. Measure O to R once (3.0 m).
3. For every chalk mark: the distance from O, the distance from R, and the side of the line O to R (p7 side = +x).

All measurements are in `configs/floor_points.yaml`.

## Calculate

```bash
uv run python scripts/calibration/calibrate_pose.py
```

For every camera: finds the board in each placement video, drops a placement that is more than 6 cm off from the others (a measuring slip), and solves the camera position.

Output: `configs/calibration/camN_pose.yaml` with the position, angle, placements used and error.

## Results

| Camera | Placements used | Error | Position x, y, height (m) |
|---|---|---|---|
| cam1 | p1, p5, p6, p7, p8 | 6.0 px | -0.67, 1.53, 2.11 |
| cam2 | p1, p5, p6, p10 | 3.2 px | 1.27, 1.54, 2.06 |
| cam3 | p1, p2, p3, p4, p7, p9, p11, p13 | 4.5 px | 1.26, -2.86, 2.13 |
| cam4 | p1, p2, p4, p5, p7, p8, p9, p11 | 3.6 px | -0.82, -2.89, 2.13 |

No placement was dropped. The cameras agree on the car position within a few cm.

## Redo when

- A camera moves, even a little: redo its placements and run the script again.
- The chalk marks are gone: measure again first.

Limitation: moving the board by hand and measuring every spot is slow. Plan: permanent markers on the floor, then it is one recording.
