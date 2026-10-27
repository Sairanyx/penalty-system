import cv2
import os

video_path = "data/raw/Try7.mp4"
out_dir = "data/debug/ceiling_try7_targeted"
os.makedirs(out_dir, exist_ok=True)

cap = cv2.VideoCapture(video_path)
fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

# Sampling second 6.0 and dense steps across 8.0 to 9.2
timestamps = [5.8, 6.0, 6.2, 8.0, 8.2, 8.4, 8.6, 8.8, 9.0, 9.2]

dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
params = cv2.aruco.DetectorParameters()
params.minMarkerPerimeterRate = 0.005
params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
detector = cv2.aruco.ArucoDetector(dictionary, params)

print("--- Testing frames at 6.0s and 8.0s-9.2s ---")
for sec in timestamps:
    frame_idx = int(sec * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ret, frame = cap.read()
    if not ret:
        continue
    
    fname = f"frame_{sec:.1f}s.jpg"
    cv2.imwrite(f"{out_dir}/{fname}", frame)
    
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    corners, ids, rejected = detector.detectMarkers(gray)
    
    if ids is not None and len(ids) > 0:
        print(f"[{fname}] SUCCESS! Detected ID(s): {ids.flatten().tolist()}")
    else:
        print(f"[{fname}] Missed (rejected candidates: {len(rejected)})")

cap.release()
