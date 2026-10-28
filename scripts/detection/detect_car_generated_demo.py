"""
Runs Claudia's YOLO model on the 4 videos of a session and saves where the car is in every frame.

    uv run python scripts/detection/detect_car.py --session 2026-10-13_s01_track2_centre

Result: data/processed/<session>/detections/cam1.csv ... cam4.csv
Format: docs/pipeline/detection_calibration.md
"""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor

import cv2
from ultralytics import YOLO

from penalty_system import config

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
MODEL = config.PROJECT_ROOT / "models" / "weights.pt"
IMAGE_SIZE = 512          # the size the model was trained on


def detect_camera(video, out_file):
    """Goes through one video frame by frame and writes one row per frame where the car is found."""
    model = YOLO(MODEL)               # every camera gets its own model, they can not share one
    cap = cv2.VideoCapture(str(video))
    frame = 0
    rows = 0

    with open(out_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time_ms", "x", "y", "frame", "confidence"])
        while True:
            ok, image = cap.read()
            if not ok:
                break
            time_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            boxes = model(image, imgsz=IMAGE_SIZE, verbose=False)[0].boxes
            if len(boxes) > 0:
                best = int(boxes.conf.argmax())                   # the box the model is most sure about
                x, y, _, _ = boxes.xywh[best].tolist()            # centre of the box, in original pixels
                writer.writerow([round(time_ms, 1), round(x, 1), round(y, 1), frame, round(float(boxes.conf[best]), 3)])
                rows += 1
            frame += 1

    cap.release()
    return f"{video.stem}: car found in {rows} of {frame} frames"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="e.g. 2026-10-13_s01_track2_centre")
    args = parser.parse_args()

    cfg = config.load_config()
    videos = config.raw_dir(cfg) / args.session
    out = config.processed_dir(cfg) / args.session / "detections"
    out.mkdir(parents=True, exist_ok=True)

    # the 4 cameras do not depend on each other, so they run at the same time
    with ThreadPoolExecutor(len(CAMERAS)) as pool:
        jobs = [pool.submit(detect_camera, videos / f"{cam}.mp4", out / f"{cam}.csv") for cam in CAMERAS]
        for job in jobs:
            print(job.result())
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()
