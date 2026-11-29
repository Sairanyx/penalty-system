"""Try different corner refinement methods on one frame from Video A.

Run from the repository root with at least 31 extracted JPEGs in
data/processed/frames_video_a. The script prints the decoded IDs and
rejected candidate count for each method it tries, stopping at the
first successful decode."""

import cv2
import glob

frame_paths = sorted(glob.glob("data/processed/frames_video_a/*.jpg"))
# Use index 30 in the sorted list, around the 10-second mark.
img = cv2.imread(frame_paths[30])
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)

refine_methods = [
    ("NONE", cv2.aruco.CORNER_REFINE_NONE),
    ("SUBPIX", cv2.aruco.CORNER_REFINE_SUBPIX),
    ("CONTOUR", cv2.aruco.CORNER_REFINE_CONTOUR),
    ("APRILTAG", cv2.aruco.CORNER_REFINE_APRILTAG),
]

detected = False
for name, method in refine_methods:
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = method
    # Keep the size and threshold settings fixed while changing refinement.
    params.minMarkerPerimeterRate = 0.005
    params.adaptiveThreshConstant = 7
    params.minDistanceToBorder = 1
    
    det = cv2.aruco.ArucoDetector(dictionary, params)
    corners, ids, rejected = det.detectMarkers(gray)
    
    print(f"Refinement: {name:<10} | Found IDs: {ids.flatten().tolist() if ids is not None else 'None'} | Rejected: {len(rejected)}")
    if ids is not None:
        detected = True
        break

if not detected:
    print("\nNext step: crop the car region directly to inspect pixel resolution of the marker.")
