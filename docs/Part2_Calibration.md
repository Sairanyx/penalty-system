# Part 2 - Calibration

Owner: Calibration and geometry role.

**Goal:** for every camera, a function that turns a pixel into a position
in metres, in one shared coordinate system.

A wrong calibration gives no error message - penalties are just quietly
wrong. Always validate (section 5).

---

## 1. How a camera works

A camera is **a point with a ray going out through each pixel**:

```
            camera
               *
              /|\
             / | \        each pixel = one ray into the room
            /  |  \
  --------x----x----x--------  floor
```

A pixel tells us **which ray**, not how far along it. The position is
where the ray hits a plane of **known height** - the floor, or the car's
roof.

| Name | Describes | Changes when | How we get it |
|------|-----------|--------------|---------------|
| **Intrinsics (K) + distortion** | Lens: focal length, image centre, bending | Zoom, focus, resolution change | ChArUco board photos |
| **Extrinsics (R, t)** | Where the camera is and points | **Camera moves at all** | Measured floor points |

---

## 2. Step A - Lens (intrinsics)

1. Print a **ChArUco board** (chessboard with ArUco markers - works when
   partly visible). Mount it **flat and rigid**. **Measure the printed
   square size** - printers scale.
2. **20-30 sharp photos per camera**, board in every part of the image
   (**especially corners and edges**), tilted at different angles
3. OpenCV solves for K and distortion

Can be done **on a desk before mounting**, with the same resolution and a
locked focus. Fisheye lenses use `cv2.fisheye` instead.

```python
aruco = cv2.aruco
board = aruco.CharucoBoard((7, 5), 0.040, 0.030,                # squares, square size, marker size (m)
                           aruco.getPredefinedDictionary(aruco.DICT_5X5_100))
detector = aruco.CharucoDetector(board)

obj_pts, img_pts = [], []
for path in glob.glob("calib/cam1/*.jpg"):
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    corners, ids, _, _ = detector.detectBoard(img)
    if ids is not None and len(ids) >= 6:
        o, i = board.matchImagePoints(corners, ids)
        obj_pts.append(o)
        img_pts.append(i)

err, K, dist, _, _ = cv2.calibrateCamera(obj_pts, img_pts, img.shape[::-1], None, None)
```

**Reprojection error** `err`: < 0.5 px good, 0.5-1 px acceptable, > 1 px
redo (blur, bent board, edges not covered).

---

## 3. Step B - Pose (extrinsics)

### World coordinates

- **Origin:** a tape cross on the floor, e.g. a track corner
- **+x** along a track edge, **+y** 90 degrees counter-clockwise from +x
  (seen from above), so **+z points up**
- Written into `configs/cameras.yaml`, never changed

### Floor points

Points on the floor with measured positions that the camera can see. From
the pairs (metres <-> pixel) OpenCV works out where the camera is.

| Option | Pros | Cons |
|--------|------|------|
| Tape crosses, clicked by hand | Cheapest | Click errors, slow |
| **ArUco markers on the floor** (A4) | **Automatic, sub-pixel precise** | Printing, must lie flat |
| Corners of the orange tape | Already there | Hard to pinpoint on curves |

**Recommendation:** 8-12 ArUco markers per camera view, spread over the
whole area. With ~80% overlap, markers seen by several cameras put all
four into the same coordinate system.

### Measuring

- Measure **every point from the origin**, not point to point
- True right angle with the **3-4-5 rule** (3 m along x, 4 m along y, 5 m apart)
- Laser distance meter beats a tape, measure each point twice

### Code

```python
world = np.array([[0, 0, 0], [2.0, 0, 0], [2.0, 1.5, 0], ...], dtype=np.float32)   # metres
pixels = np.array([[412, 880], [1510, 862], [1302, 311], ...], dtype=np.float32)

ok, rvec, tvec = cv2.solvePnP(world, pixels, K, dist)
R, _ = cv2.Rodrigues(rvec)
cam_pos = (-R.T @ tvec).ravel()     # camera position - must match reality
```

---

## 4. Homography or full pose

| | Homography | **Full pose** |
|---|---|---|
| What | 3x3 matrix, pixel to floor | Follows the real ray |
| Needs | 4+ floor points | Lens + floor points |
| Works for | **Floor only** | **Any height** |

**Why height matters:** a slanted camera sees the car's roof. Projected
onto the floor, that point lands too far away: error = height x tan(angle).

| Angle from vertical | Error, point 12 cm high |
|---------------------|-------------------------|
| 30 degrees | 7 cm |
| 45 degrees | 12 cm |
| 60 degrees | 21 cm |

The car is ~18.5 cm wide, so this decides penalties.

**Fix:** track a point of known height (marker on the roof) and intersect
the ray with that plane:

```python
def pixel_to_world(u, v, K, dist, R, tvec, h=0.0):
    """Pixel -> world point on the plane at height h (metres)."""
    p = cv2.undistortPoints(np.array([[[u, v]]], np.float32), K, dist)[0, 0]
    ray = R.T @ np.array([p[0], p[1], 1.0])     # ray direction in world
    cam = (-R.T @ tvec).ravel()                 # ray starts at the camera
    s = (h - cam[2]) / ray[2]                   # distance along the ray to height h
    return cam + s * ray                        # [x, y, h]
```

**Recommendation: full pose.** A homography is fine for quick tests and
for things on the floor (the track map, Part 5).

---

## 5. Validation

1. Reprojection error < 0.5 px
2. `cam_pos` matches where the camera hangs
3. **Overlay:** draw world points back onto the image (`cv2.projectPoints`)
   - they must sit on the real tape
4. **Held-out points:** 2-3 measured points not used for calibration -
   error in cm
5. **Cross-camera:** an object seen by several cameras gives the same (x, y)

---

## 6. Camera placement

Cannot be fixed in software later:

- As steep (close to straight down) as possible
- Every part of the track seen by at least 2 cameras
- Tape edge at the far side still several pixels wide
- No glare from lights or shiny floor

---

## 7. Do we need this with a good camera?

**Yes.** No camera knows where it hangs or how it is tilted, so the pose
is always needed. Good lenses still distort a little, most at the edges -
where slanted cameras see the far side. If a camera comes with factory
calibration, verify it with the board. A good camera makes calibration
more accurate, not unnecessary.

---

## 8. Demo-first steps

1. Lens calibration, one camera
2. Origin, axes, 8 floor markers measured
3. `solvePnP`, check camera position
4. Overlay and held-out points
5. Save to `configs/cameras.yaml`, repeat for cameras 2-4

---

## 9. Libraries

| Library | Used for |
|---------|----------|
| **OpenCV** `cv2.aruco` | ChArUco board, floor markers |
| `calibrateCamera` / `cv2.fisheye.calibrate` | Lens |
| `solvePnP`, `Rodrigues` | Pose |
| `undistortPoints`, `projectPoints` | Pixel to ray, overlay check |
| `findHomography`, `warpPerspective` | Floor-only mapping, bird's-eye view |
| **NumPy** | Matrix maths |
| PyYAML | Store results in `cameras.yaml` |

Printable ChArUco boards: calib.io pattern generator.

---

## 10. Deliverables

1. ChArUco board and floor markers
2. Lens calibration per camera, with error
3. World coordinates defined and marked on the floor
4. Pose per camera
5. `pixel_to_world()` for the team
6. Validation: overlay images, held-out errors in cm

Idea: leave a few markers permanently outside the track to check every
session whether a camera moved.

---

## 11. Open questions

- [ ] Lens type - normal or fisheye?
- [ ] Can focus be locked?
- [ ] Mounting angle?
- [ ] Factory calibration available?
- [ ] Origin and +x direction
