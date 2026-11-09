import cv2
import os

os.makedirs("data/debug", exist_ok=True)

# Frames 30 through 35
for frame_idx in range(30, 36):
    img_path = f"data/processed/frames_video_a/frame_{frame_idx:04d}.jpg"
    img = cv2.imread(img_path)
    if img is None:
        continue
    h, w = img.shape[:2]
    # Widen the window around the lower track section:
    # y: 35% to 80%, x: 10% to 55%
    crop = img[int(h*0.35):int(h*0.80), int(w*0.10):int(w*0.55)]
    out_path = f"data/debug/car_crop_{frame_idx:02d}.jpg"
    cv2.imwrite(out_path, crop)
    print(f"Saved {out_path}")
