import cv2

dict_types = [
    ("DICT_4X4_50", cv2.aruco.DICT_4X4_50),
    ("DICT_4X4_100", cv2.aruco.DICT_4X4_100),
    ("DICT_5X5_50", cv2.aruco.DICT_5X5_50),
]

target_frames = [
    "data/processed/frames_video_a/frame_0001.jpg",
    "data/processed/frames_video_a/frame_0002.jpg",
    "data/processed/frames_video_a/frame_0003.jpg",
    "data/processed/frames_video_a/frame_0106.jpg",
    "data/processed/frames_video_a/frame_0107.jpg",
    "data/processed/frames_video_a/frame_0108.jpg",
]

params = cv2.aruco.DetectorParameters()
params.minMarkerPerimeterRate = 0.005

print("Testing stationary bookend frames...")

found = False
for path in target_frames:
    img = cv2.imread(path)
    if img is None:
        continue
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    for name, d_val in dict_types:
        det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(d_val), params)
        corners, ids, rejected = det.detectMarkers(gray)
        if ids is not None:
            print(f"--> [SUCCESS] Found in {path} with {name}! IDs: {ids.flatten().tolist()}")
            found = True
            break
    if found:
        break

if not found:
    print("\nNo marker detected in bookend frames either.")
