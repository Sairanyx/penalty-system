"""
Car detections in pixels (Claudia's YOLO csv, one per camera) -> car positions on the floor in metres.

    uv run python scripts/fusion/detections_to_world.py --session 2026-10-26_s07_laps

Input:  data/processed/<session>/detections/cam1.csv ... cam4.csv
        columns (any order): time_ms, x, y, frame, confidence
        x, y = centre of the car box in pixels of the original video (2880 x 1616)
Output: data/processed/<session>/world/cam1.csv ... cam4.csv
        columns: frame, time_ms, x_m, y_m, confidence
        This is what fusion (Shahana) reads.
"""

import argparse
import csv

import numpy as np

from penalty_system import config
from penalty_system.calibration.geometry import Camera
from tqdm import tqdm

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]


def read_detections(path):
    """Claudia's csv -> list of rows as dicts. Columns are found by their name, so the order does not matter."""
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    """Turn the car pixels of every camera into floor positions in metres, one world csv per camera."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True, help="e.g. 2026-10-26_s07_laps")
    args = parser.parse_args()

    folder = config.processed_dir(config.load_config()) / args.session
    # the box centre is about half way up the car, not on the floor
    height = config.load_config("penalties")["car"]["height_metres"] / 2
    (folder / "world").mkdir(parents=True, exist_ok=True)

    for cam in tqdm(CAMERAS, desc="  Pixels to metres", unit="camera", ncols=70):
        path = folder / "detections" / f"{cam}.csv"
        if not path.exists():
            print(f"{cam}: no detections file, skipped")
            continue
        rows = read_detections(path)
        if not rows:
            print(f"{cam}: empty file, skipped")
            continue

        pixels = np.array([[float(r["x"]), float(r["y"])] for r in rows])
        world = Camera(cam).pixel_to_world(pixels, height=height)

        with open(folder / "world" / f"{cam}.csv", "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["frame", "time_ms", "x_m", "y_m", "confidence"])
            for r, (x, y, _) in zip(rows, world):
                writer.writerow([int(r["frame"]), float(r["time_ms"]), round(float(x), 4), round(float(y), 4),
                                 float(r["confidence"])])
        print(f"{cam}: {len(rows)} detections -> world/{cam}.csv")


if __name__ == "__main__":
    main()
