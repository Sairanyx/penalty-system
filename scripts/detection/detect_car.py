import argparse
from concurrent.futures import ThreadPoolExecutor

import cv2
from tqdm import tqdm
from ultralytics import YOLO

from penalty_system import config


def parse_args():
    parser = argparse.ArgumentParser(description="Run YOLO car detection on a 4-camera session.")
    parser.add_argument("--session", type=str, required=True, help="Session folder name")
    parser.add_argument("--weights", type=str, default=str(config.PROJECT_ROOT / "models" / "weights.pt"), help="Path to YOLO model weights")
    return parser.parse_args()


def detect_one_camera(cam_idx, video_path, csv_path, weights):
    """Find the car in every frame of one camera and write it to a csv. Runs in its own thread."""
    model = YOLO(weights)                     # every thread gets its own model, sharing one can mix up results
    cap = cv2.VideoCapture(str(video_path))
    frame_idx = 0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    bar = tqdm(total=total, desc=f"  cam{cam_idx}", unit="frame", ncols=70, position=cam_idx - 1)

    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("time_ms,x,y,frame,confidence\n")

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            time_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            results = model(frame, imgsz=512, verbose=False)

            best_box = None
            max_conf = 0.0

            for r in results:
                for box in r.boxes:
                    conf = float(box.conf[0])
                    if conf > max_conf:
                        max_conf = conf
                        best_box = box

            if best_box is not None:
                x_center, y_center = best_box.xywh[0].tolist()[:2]
                f.write(f"{time_ms:.1f},{x_center:.1f},{y_center:.1f},{frame_idx},{max_conf:.4f}\n")

            frame_idx += 1
            bar.update(1)

    bar.close()
    cap.release()


def main():
    args = parse_args()
    session = args.session

    cfg = config.load_config()
    raw_dir = config.raw_dir(cfg) / session    # uses DATA_DIR from .env if set
    output_dir = config.processed_dir(cfg) / session / "detections"
    output_dir.mkdir(parents=True, exist_ok=True)

    if not raw_dir.exists():
        print(f"Error: Raw directory not found: {raw_dir}")
        return

    # the 4 cameras at the same time, one thread each
    with ThreadPoolExecutor(4) as pool:
        jobs = []
        for cam_idx in range(1, 5):
            video_path = raw_dir / f"cam{cam_idx}.mp4"
            if not video_path.exists():
                print(f"Warning: {video_path} not found, skipping cam{cam_idx}.")
                continue
            csv_path = output_dir / f"cam{cam_idx}.csv"
            jobs.append(pool.submit(detect_one_camera, cam_idx, video_path, csv_path, args.weights))

        for job in jobs:
            job.result()                       # shows the error if a camera failed

    print(f"\nAll detections complete. CSVs saved to {output_dir}")


if __name__ == "__main__":
    main()