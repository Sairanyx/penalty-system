"""Try several marker dictionaries on a short stretch of Video A.

Run from the repository root with the extracted JPEGs in
data/processed/frames_video_a. The script checks frames near 10 seconds
where the car is visible. It reports the first decoded IDs or, if none
decode, the rejected candidate count for one frame."""

import cv2
import glob

dict_names = [
    ("DICT_4X4_50", cv2.aruco.DICT_4X4_50),
    ("DICT_4X4_100", cv2.aruco.DICT_4X4_100),
    ("DICT_5X5_50", cv2.aruco.DICT_5X5_50),
    ("DICT_5X5_100", cv2.aruco.DICT_5X5_100),
    ("DICT_APRILTAG_36h11", cv2.aruco.DICT_APRILTAG_36h11),
]

test_frames = sorted(glob.glob("data/processed/frames_video_a/*.jpg"))[28:36]

params = cv2.aruco.DetectorParameters()
# Let the detector consider smaller candidates from the distant camera.
params.adaptiveThreshWinSizeMin = 3
params.adaptiveThreshWinSizeMax = 23
params.adaptiveThreshWinSizeStep = 4
params.minMarkerPerimeterRate = 0.01
params.polygonalApproxAccuracyRate = 0.05

print(f"Testing {len(test_frames)} frames around 10s mark...")

found = False
for path in test_frames:
    img = cv2.imread(path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    for d_name, d_val in dict_names:
        d = cv2.aruco.getPredefinedDictionary(d_val)
        det = cv2.aruco.ArucoDetector(d, params)
        corners, ids, rejected = det.detectMarkers(gray)
        
        if ids is not None and len(ids) > 0:
            print(f"--> [SUCCESS] Frame {path} detected with {d_name}! IDs: {ids.flatten().tolist()}")
            found = True
            break
    if found:
        break

# Rejected quadrilaterals show that the detector found shapes it could not decode.
if not found:
    print("\nNo detection yet with loosened thresholds. Checking rejected candidates count...")
    det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), params)
    img = cv2.imread(test_frames[2])
    corners, ids, rejected = det.detectMarkers(img)
    print(f"Candidate quadrilaterals found and rejected: {len(rejected)}")
