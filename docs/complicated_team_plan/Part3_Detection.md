# Part 3 - Detection

Owner: Claudia, with Eddie helping (see Part 6).

**Goal:** find the car in each frame of each camera and output its pixel
position and heading.

---

## 1. The job

```
frame (cam2, frame 1840)  -->  [ DETECTOR ]  -->  u=812, v=447, heading, confidence
```

Runs per camera. Combining cameras is Part 4.

The output format is fixed, so the method inside can be swapped later
without changing Parts 4-6. Output:

- **Position (u, v)** of a point at a **known height** - needed to convert
  to metres (Part 2). A marker on the roof at 0.12 m works, the centre of a
  blob does not.
- **Heading** - penalties use the car's edges: position + heading + car
  size = the car's rectangle on the floor.
- **Confidence**, and "not found" when the car is not visible.

---

## 2. Images in OpenCV

- A frame is a NumPy array, `height x width x 3`, values 0-255
- OpenCV uses **BGR**, not RGB
- For colour work convert to **HSV** (hue = colour, saturation, value =
  brightness). Hue stays stable when brightness changes. OpenCV hue is 0-179.

```python
hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
```

---

## 3. Options

### A. Background subtraction

Learns the empty scene. Anything different is a blob. Biggest blob = car.

```python
bg = cv2.createBackgroundSubtractorMOG2(history=500, detectShadows=True)
mask = bg.apply(frame)                                        # 255 moving, 127 shadow
mask = cv2.threshold(mask, 200, 255, cv2.THRESH_BINARY)[1]   # drop shadows
contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
car = max(contours, key=cv2.contourArea)
```

- No car changes, no training, works in an hour
- Detects anything moving (people, shadows). A stopped car fades into the
  background. No heading, no known-height point

### B. Colour sticker

Sticker in a colour found nowhere else, keep only that hue. Two colours
(front / rear) give heading.

```python
mask = cv2.inRange(hsv, (40, 80, 80), (80, 255, 255))   # green
```

- Simple and fast
- **Not orange, white or red** (track tape). Sensitive to lighting.

### C. ArUco marker

Printed black and white square with an ID. OpenCV returns its 4 corners
with sub-pixel precision: centre = position, corner order = heading.

```python
aruco = cv2.aruco
detector = aruco.ArucoDetector(aruco.getPredefinedDictionary(aruco.DICT_4X4_50),
                               aruco.DetectorParameters())
corners, ids, _ = detector.detectMarkers(frame)
if ids is not None:
    c = corners[0][0]            # top-left, top-right, bottom-right, bottom-left
    u, v = c.mean(axis=0)        # centre
    front = (c[0] + c[1]) / 2    # top edge middle = car's nose
```

Compute heading in metres, not pixels: convert centre and front with
`pixel_to_world()` (Part 2) and take the angle.

- No training, very accurate, heading, known height, almost no false
  detections. Generates training labels for option D.
- Needs permission to modify the car. Must be large enough in the image.
- Variant: AprilTag (`DICT_APRILTAG_36h11`), more robust to blur and angle.

### D. Trained detector

A network pretrained on millions of images, **fine-tuned** on labelled
frames of our car.

| Output | Gives |
|--------|-------|
| Bounding box | Rough position, no heading |
| Oriented box | Position + heading |
| **Keypoints** (e.g. 4 wheel contacts) | **Floor-level points (no height error) + heading** |

| Model | Licence |
|-------|---------|
| Ultralytics YOLO (YOLO11, YOLO26) | AGPL-3.0 - our code must be open too |
| RF-DETR | Apache 2.0 |
| RTMDet / RTMPose (MMDetection / MMPose) | Apache 2.0 |

- No car changes in the final system, handles occlusion and lighting better
- Needs 1,000-2,000 labelled frames, a GPU, weeks of work

**Train in Docker** (official PyTorch CUDA image), so training runs the
same on any machine with an NVIDIA GPU. See Part 0.

---

## 4. Comparison

| | Background | Colour | **ArUco** | Trained |
|---|---|---|---|---|
| Time to working | 1 hour | 1 day | **1 day** | 2-4 weeks |
| Modify car | No | Yes | Yes | No |
| Training | No | No | **No** | Yes |
| Accuracy | Low | Medium | **High** | Medium-high |
| Heading | No | 2 colours | **Yes** | OBB / keypoints |
| False detections | Many | Some | **Almost none** | Few |

**Recommendation**

1. **Demo: ArUco on the roof**
2. No marker allowed: background subtraction + colour sticker for the demo,
   then a trained detector with manual labels
3. After the demo: train a marker-free model on ArUco auto-labels and
   compare it against the marker

---

## 5. Annotations

An annotation is the correct answer for a piece of data. Two kinds:

| Kind | What | Used for |
|------|------|----------|
| Image | Where the car is in a frame | Training the detector, measuring detection accuracy |
| **Event** | "Boundary touch at 83.4 s, turn 2" | Checking penalties against a human - **needed even without ML** (Part 6) |

### Image annotation workflow

1. **Sample frames** - ~1 per second per camera, plus hard cases (edges,
   occlusion, blur, lighting, people, car on the boundary)
2. **Write a one-page guide** first - what the box includes, keypoint
   definitions, partly visible car
3. **Label in CVAT** - interpolation between keyframes saves 60-80%
4. **Pre-label** with a quick model after ~300 frames, then only correct
5. **Review** a 10% sample by a second person
6. **Split by session**, not frame. Lock the test set away.

Formats: YOLO (`class cx cy w h` per line, normalised) or COCO (JSON).
CVAT exports both.

### Auto-annotation with ArUco

The marker gives position and heading every frame - labels by script.

**Trap:** the model may learn "find the marker". Fix: paint the marker out
of training images (`cv2.inpaint`), and test on marker-free recordings
labelled by hand.

---

## 6. Pitfalls

**Motion blur** - set a short manual exposure (Part 1):

| Exposure | Car at 2 m/s moves |
|----------|--------------------|
| 1/30 s | 6.7 cm - marker unreadable |
| 1/250 s | 8 mm |
| 1/1000 s | 2 mm |

**Marker size** - ArUco needs ~20-30 px across. At the far side of a
slanted camera a 10 cm marker may be only 20-25 px. Use the largest marker
the roof allows and a 4x4 dictionary. Test early.

**Also:** occlusion (return "not found", other cameras cover it), people
and reflections (mainly options A and B), rolling shutter (minor at our
speeds).

---

## 7. Output format

One CSV per camera per session, same format for every method:

```
frame, time_s, found, u, v, front_u, front_v, confidence, method
1840, 61.33, 1, 812.4, 447.1, 830.2, 440.8, 0.97, aruco
1841, 61.37, 0, , , , , 0.00, aruco
```

---

## 8. Measuring quality

- **Detection rate** - % of visible frames where the car was found
- **False detections** - found where it is not
- **Pixel accuracy** - distance to ground truth (ArUco)
- ML: precision, recall, mAP on held-out sessions

---

## 9. Libraries

| Library | Used for |
|---------|----------|
| **OpenCV** - `cv2.aruco`, `cvtColor`, `inRange`, `createBackgroundSubtractorMOG2`, `findContours`, `inpaint` | Classical detection, markers |
| **NumPy** | Frames, centre and heading maths |
| **pandas** | Detection CSVs |
| Ultralytics / rfdetr / MMDetection | Trained detector (later) |
| PyTorch | Runs the ML models (GPU) |
| Docker | Reproducible training environment (PyTorch + CUDA) |
| **CVAT** | Annotation (itself runs in Docker) |

---

## 10. Deliverables

1. Marker type and size, tested at the worst camera position
2. Detector writing the output CSV per camera
3. Visualisation video (detections drawn on frames)
4. Detection rate and failure analysis
5. Later: trained model, auto-labels, comparison against the marker

---

## 11. Open questions

- [ ] **Can we put a marker on the car?** Decides the plan.
- [ ] Is a trained model expected, or is ArUco + geometry enough?
- [ ] Did Amin mean image annotations, event annotations, or both?
- [ ] Cloud annotation tools allowed, or must data stay local?
- [ ] AGPL acceptable?
