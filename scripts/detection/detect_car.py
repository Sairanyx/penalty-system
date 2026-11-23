import argparse
from concurrent.futures import ThreadPoolExecutor

import cv2
from tqdm import tqdm
from ultralytics import YOLO

from penalty_system import config
from penalty_system.capture.session import read_session

BATCH = 16       # frames given to YOLO at once


def parse_args():
    parser = argparse.ArgumentParser(description="Run YOLO car detection on a 4-camera session.")
    parser.add_argument("--session", type=str, required=True, help="Session folder name")
    parser.add_argument("--weights", type=str, default=str(config.PROJECT_ROOT / "models" / "weights.pt"), help="Path to YOLO model weights")
    return parser.parse_args()


def detect_one_camera(cam_idx, video_path, csv_path, weights, flash_frame):
    """Find the car in every frame of one camera from its flash on, and write it to a csv. Runs in its own thread."""
    model = YOLO(weights)                     # every thread gets its own model, sharing one can mix up results
    cap = cv2.VideoCapture(str(video_path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    for _ in range(flash_frame):
        cap.grab()                            # before the flash nothing counts: read past it without YOLO
    frame_idx = flash_frame                   # keep the real frame numbers, so the times stay right too

    bar = tqdm(total=total - flash_frame, desc=f"  cam{cam_idx}", unit="frame", ncols=70, position=cam_idx - 1)

    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("time_ms,x,y,frame,confidence\n")

        while True:
            # read up to 16 frames
            frames = []
            times = []
            while len(frames) < BATCH:
                ret, frame = cap.read()
                if not ret:
                    break
                frames.append(frame)
                times.append(cap.get(cv2.CAP_PROP_POS_MSEC))
            if not frames:
                break                              # end of the video

            # YOLO looks at all 16 frames in one go, much faster on the GPU. quantize=16 = faster, smaller numbers
            results = model(frames, imgsz=512, verbose=False, quantize=16)

            for r, time_ms in zip(results, times):
                best_box = None
                max_conf = 0.0
                for box in r.boxes:
                    conf = float(box.conf[0])
                    if conf > max_conf:
                        max_conf = conf
                        best_box = box

                if best_box is not None:
                    x_center, y_center = best_box.xywh[0].tolist()[:2]
                    f.write(f"{time_ms:.1f},{x_center:.1f},{y_center:.1f},{frame_idx},{max_conf:.4f}\n")

                frame_idx += 1
            bar.update(len(frames))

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

    flash_frames = read_session(raw_dir).get("flash_frames") or {}

    # the 4 cameras at the same time, one thread each
    with ThreadPoolExecutor(4) as pool:
        jobs = []
        for cam_idx in range(1, 5):
            video_path = raw_dir / f"cam{cam_idx}.mp4"
            if not video_path.exists():
                print(f"Warning: {video_path} not found, skipping cam{cam_idx}.")
                continue
            csv_path = output_dir / f"cam{cam_idx}.csv"
            flash_frame = flash_frames.get(f"cam{cam_idx}", 0)     # 0 when there is no flash, then from the start
            jobs.append(pool.submit(detect_one_camera, cam_idx, video_path, csv_path, args.weights, flash_frame))

        for job in jobs:
            job.result()                       # shows the error if a camera failed

    print(f"\nAll detections complete. CSVs saved to {output_dir}")


if __name__ == "__main__":
    main()
