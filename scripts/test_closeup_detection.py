import cv2
import glob
import os

dictionaries = [
    ("DICT_4X4_50", cv2.aruco.DICT_4X4_50),
    ("DICT_4X4_100", cv2.aruco.DICT_4X4_100),
    ("DICT_4X4_250", cv2.aruco.DICT_4X4_250),
    ("DICT_5X5_50", cv2.aruco.DICT_5X5_50),
    ("DICT_APRILTAG_36h11", cv2.aruco.DICT_APRILTAG_36h11),
]

params = cv2.aruco.DetectorParameters()
params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX

frames = sorted(glob.glob("data/debug/closeup_frames/*.jpg"))
print(f"Testing {len(frames)} close-up frames...\n")

for fpath in frames:
    img = cv2.imread(fpath)
    if img is None:
        continue
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    print(f"=== {os.path.basename(fpath)} ===")
    for d_name, d_val in dictionaries:
        d = cv2.aruco.getPredefinedDictionary(d_val)
        det = cv2.aruco.ArucoDetector(d, params)
        corners, ids, rejected = det.detectMarkers(gray)
        
        if ids is not None and len(ids) > 0:
            print(f"  [FOUND] {d_name} -> IDs: {ids.flatten().tolist()}")
        else:
            print(f"  [MISS]  {d_name} (rejected: {len(rejected)})")
