import cv2
import os

img = cv2.imread("data/processed/frames_video_a/frame_0030.jpg")
h, w = img.shape[:2]

# In frame 30 (around 10s), the car is in the lower-left area
# Let's crop a generous window around where the car drives
crop = img[int(h*0.45):int(h*0.75), int(w*0.20):int(w*0.50)]
os.makedirs("data/debug", exist_ok=True)
cv2.imwrite("data/debug/car_crop_30.jpg", crop)
print(f"Saved cropped car region to data/debug/car_crop_30.jpg (Dimensions: {crop.shape[1]}x{crop.shape[0]})")
