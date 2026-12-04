"""Crop frame 30 of Video A to inspect the roof marker.

Run from the repository root with the extracted frame in
data/processed/frames_video_a. Open the crop in data/debug to see how
much detail is visible on the marker around the 10-second mark."""

import cv2
import os

img = cv2.imread("data/processed/frames_video_a/frame_0030.jpg")
h, w = img.shape[:2]

# Use fractions of the image dimensions to cover the lower-left track area.
crop = img[int(h*0.45):int(h*0.75), int(w*0.20):int(w*0.50)]
os.makedirs("data/debug", exist_ok=True)
cv2.imwrite("data/debug/car_crop_30.jpg", crop)
print(f"Saved cropped car region to data/debug/car_crop_30.jpg (Dimensions: {crop.shape[1]}x{crop.shape[0]})")
