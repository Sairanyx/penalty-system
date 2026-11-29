"""Scan the extracted Video A frames with the original ArUco settings.

Run from the repository root with JPEGs in data/processed/frames_video_a.
The summary counts frames with any decoded marker and lists the IDs so
you can check whether the car's roof marker, ID 0, was among them."""

import cv2
import glob
import os

# Use the same dictionary as the printed roof marker.
dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
parameters = cv2.aruco.DetectorParameters()
detector = cv2.aruco.ArucoDetector(dictionary, parameters)

frame_paths = sorted(glob.glob("data/processed/frames_video_a/*.jpg"))

print(f"Scanning all {len(frame_paths)} frames...")

detected_frames = []
all_found_ids = set()

for path in frame_paths:
    img = cv2.imread(path)
    corners, ids, rejected = detector.detectMarkers(img)
    
    if ids is not None:
        flat_ids = ids.flatten().tolist()
        all_found_ids.update(flat_ids)
        detected_frames.append((os.path.basename(path), flat_ids))

print("\n--- RESULTS ---")
print(f"Frames with any marker detected: {len(detected_frames)} / {len(frame_paths)}")
print(f"Unique marker IDs found across all frames: {all_found_ids}")

if detected_frames:
    print("\nFirst few detections:")
    for fname, ids in detected_frames[:5]:
        print(f"  {fname}: IDs {ids}")