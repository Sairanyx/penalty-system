import cv2
import glob

frame_paths = sorted(glob.glob("data/processed/frames_video_a/*.jpg"))
# Pick frame 30 (around 10s mark)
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
    params.minMarkerPerimeterRate = 0.005  # down to 0.5% image perimeter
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
