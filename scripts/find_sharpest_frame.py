import cv2
import glob
import os

frames = sorted(glob.glob("data/processed/frames_video_a/*.jpg"))
scores = []

for p in frames:
    img = cv2.imread(p)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Laplacian variance measures edge sharpness (higher = sharper, less blur)
    score = cv2.Laplacian(gray, cv2.CV_64F).var()
    scores.append((score, p))

scores.sort(reverse=True)
print("Top 5 sharpest frames in Video A:")
for s, p in scores[:5]:
    print(f"  {os.path.basename(p)}: variance score = {s:.2f}")

# Also check the very first and last few frames where the car might be still
print("\nFirst 3 frames:")
for p in frames[:3]:
    print(f"  {os.path.basename(p)}")

print("\nLast 3 frames:")
for p in frames[-3:]:
    print(f"  {os.path.basename(p)}")
