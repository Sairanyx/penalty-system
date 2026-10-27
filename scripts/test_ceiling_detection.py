import cv2
import os

video_path = "data/raw/Try7.mp4"
out_dir = "data/debug/ceiling_try7"
os.makedirs(out_dir, exist_ok=True)

cap = cv2.VideoCapture(video_path)
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
duration = total_frames / fps

print(f"Video loaded: {total_frames} total frames (~{duration:.1f}s)")

# 10 evenly spaced timestamps from 2s to 42s
timestamps = [2.0, 6.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 39.0, 42.0]

dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
params = cv2.aruco.DetectorParameters()
params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
detector = cv2.aruco.ArucoDetector(dictionary, params)

detected_count = 0

print("\n--- Evaluating 10 Ceiling Frames ---")
for sec in timestamps:
    frame_idx = min(int(sec * fps), total_frames - 1)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ret, frame = cap.read()
    if not ret:
        continue
    
    img_name = f"frame_{int(sec):02d}s.jpg"
    cv2.imwrite(f"{out_dir}/{img_name}", frame)
    
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    corners, ids, rejected = detector.detectMarkers(gray)
    
    if ids is not None and len(ids) > 0:
        detected_count += 1
        print(f"[{img_name}] SUCCESS! Found ID: {ids.flatten().tolist()} (Corners: {corners[0][0].astype(int).tolist()})")
    else:
        print(f"[{img_name}] Missed. (Rejected candidate quads: {len(rejected)})")

cap.release()
print(f"\nFinal Result: {detected_count}/10 frames successfully detected.")
