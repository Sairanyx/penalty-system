"""Rank the extracted Video A frames by image sharpness.

Run from the repository root with JPEGs in data/processed/frames_video_a.
The script prints five candidates for follow-up inspection and lists the
first and last few frames, where the car may be stationary."""

import cv2
import glob
import os

frames = sorted(glob.glob("data/processed/frames_video_a/*.jpg"))
scores = []

for p in frames:
    img = cv2.imread(p)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Laplacian variance scores edges across the whole image. The track
    # or background can score well even when the roof marker is blurry.
    score = cv2.Laplacian(gray, cv2.CV_64F).var()
    scores.append((score, p))

scores.sort(reverse=True)
print("Top 5 sharpest frames in Video A:")
for s, p in scores[:5]:
    print(f"  {os.path.basename(p)}: variance score = {s:.2f}")

print("\nFirst 3 frames:")
for p in frames[:3]:
    print(f"  {os.path.basename(p)}")

print("\nLast 3 frames:")
for p in frames[-3:]:
    print(f"  {os.path.basename(p)}")
