# Floor calibration (step B): the board on the floor

The ChArUco board lies flat on the floor at several measured spots. From these the
position and angle of every camera is computed. Needs the lens calibration (step A).

## Placements

![Board placements](images/board_placements.png)

- Green = done, yellow = to do. Background is a top view made from the cameras (approximate).
- Cameras see best **across**: a camera reads the board well near the **other** camera at its end.
- Always check the target camera's live preview first: board big and clear.

## Corners A and B

![Corners A and B seen by cam1](images/board_corners_AB_cam1.jpg)

- A and B are two corners of the **pattern** (not the white border) on one long edge, 72 cm apart.
- Marked with tape on the board itself. A points to the cam1/cam2 end.
- Lay every placement turned like p1.

## Per placement

1. Board down, chalk "pN A" and "pN B" on the floor at those two corners.
2. Everyone off the mats, record 5 s:

```bash
uv run python scripts/capture/record.py --name floor_board_p4 --duration 5
```

3. Check the cameras near it:

```bash
uv run python scripts/calibration/detect_board.py --video <data folder>/raw/<session>/cam4.mp4
```

## World coordinates

![World axes](images/world_axes.png)

- Origin O = p1 A. Units: metres. z points up.
- +x across the track, towards the p7 side. -x towards the p8 side.
- +y along the track, towards the cam1/cam2 end. -y towards the cam3/cam4 end.

## Measuring (afterwards, from the chalk marks)

![Measuring example](images/measuring_example.png)

1. Chalk a point **R** on the mats, about 2.5 to 3 m from O, roughly towards -y. Inside or outside the track is fine.
2. Measure **O to R** once.
3. For every chalk mark: one straight measuring tape distance from **O**, one from **R**,
   and which side of the line O to R it is on (p7 side = +x, p8 side = -x).
   Nothing is stuck to the floor, only chalk.

| Mark | from O (m) | from R (m) | Side |
|------|------------|------------|------|
| R | | 0 | |
| p1 B | 0.72 | | |
| p2 A | | | |
| p2 B | | | |
| p3 A | | | |
| p3 B | | | |
| p4 A | | | |
| p4 B | | | |
| p5 A | | | |
| p5 B | | | |
| p6 A | | | |
| p6 B | | | |
| p7 A | | | |
| p7 B | | | |
| p8 A | | | |
| p8 B | | | |

Check: A to B is 0.72 m in every placement.

## Do not move after this

Cameras and mats stay where they are. If a camera moves, redo this step for that camera.
