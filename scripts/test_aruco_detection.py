import cv2
import glob
import os

# Initialize ArUco detector (matches configs/markers.yaml)
dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
parameters = cv2.aruco.DetectorParameters()
detector = cv2.aruco.ArucoDetector(dictionary, parameters)

# Check the first 10 extracted frames
frame_paths = sorted(glob.glob("data/processed/frames_video_a/*.jpg"))[:10]

detected_count = 0
for path in frame_paths:
    img = cv2.imread(path)
    corners, ids, rejected = detector.detectMarkers(img)
    
    if ids is not None and 0 in ids:
        detected_count += 1
        print(f"[FOUND] {os.path.basename(path)} -> Marker ID 0 detected at corners: {corners[0][0].astype(int).tolist()}")
    else:
        print(f"[MISS]  {os.path.basename(path)} -> No marker ID 0")

print(f"\nDetection rate on first 10 frames: {detected_count}/10")
