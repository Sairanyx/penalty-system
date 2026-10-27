import cv2
import os

video_path = "data/raw/Try4.mp4"
out_dir = "data/debug/closeup_frames"
os.makedirs(out_dir, exist_ok=True)

cap = cv2.VideoCapture(video_path)
fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

target_seconds = [7.0, 8.0, 9.0, 10.0]

for sec in target_seconds:
    frame_no = int(sec * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_no)
    ret, frame = cap.read()
    if ret:
        path = f"{out_dir}/frame_{int(sec)}s.jpg"
        cv2.imwrite(path, frame)
        print(f"Saved: {path} ({frame.shape[1]}x{frame.shape[0]})")

cap.release()
