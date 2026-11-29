"""
Lens calibration for one camera, from videos of the ChArUco board.
Finds the board in the videos, keeps the good frames, and computes the lens model.

    uv run python scripts/calibration/calibrate_lens.py --cam cam1 --video <video1> <video2>

Result: configs/calibration/<cam>_lens.yaml
"""

import argparse
from datetime import date

import cv2
import numpy as np
import yaml

from penalty_system.calibration.board import find_corners, load_board
from penalty_system.config import PROJECT_ROOT

STEP = 10          # look at every 10th frame, neighbouring frames are almost the same
MIN_CORNERS = 20   # only use frames where a good part of the board is seen
MAX_FRAMES = 60    # more frames make it slow without making it better


def collect_frames(videos, board, detector):
    """Find the board in the videos. Returns the matching board points (metres) and image points (pixels)."""
    board_points = []
    image_points = []
    image_size = None

    for video in videos:
        cap = cv2.VideoCapture(video)
        index = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            index += 1
            if index % STEP != 0:
                continue

            image_size = (frame.shape[1], frame.shape[0])   # width, height
            corners, ids = find_corners(detector, frame)
            if ids is None or len(ids) < MIN_CORNERS:
                continue

            # for every corner found: where it is on the board, and where it is in the image
            on_board, in_image = board.matchImagePoints(corners, ids)
            board_points.append(on_board)
            image_points.append(in_image)

        cap.release()
        print(f"{video}: {len(board_points)} good frames so far")

    return board_points, image_points, image_size


def main():
    """Find the board corners in the videos of one camera and save its lens calibration."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--cam", required=True, help="e.g. cam1")
    parser.add_argument("--video", nargs="+", required=True, help="one or more board videos of this camera")
    args = parser.parse_args()

    board, detector = load_board()
    board_points, image_points, image_size = collect_frames(args.video, board, detector)

    # keep at most MAX_FRAMES, spread evenly over all the good frames
    if len(board_points) > MAX_FRAMES:
        keep = np.linspace(0, len(board_points) - 1, MAX_FRAMES).astype(int)
        board_points = [board_points[i] for i in keep]
        image_points = [image_points[i] for i in keep]

    print(f"Calibrating with {len(board_points)} frames ...")
    # starting guess: focal length about 0.58 x the image width, centre in the middle of the image.
    # without it the calculation can get lost and return nonsense (this happened with cam2)
    width, height = image_size
    guess = np.array([[0.58 * width, 0, width / 2],
                      [0, 0.58 * width, height / 2],
                      [0, 0, 1]])
    error, camera_matrix, distortion, _, _ = cv2.calibrateCamera(
        board_points, image_points, image_size, guess, np.zeros(5),
        flags=cv2.CALIB_USE_INTRINSIC_GUESS)
    print(f"Reprojection error: {error:.3f} px (below 1 is good, below 0.5 is very good)")

    result = {
        "camera": args.cam,
        "date": date.today().isoformat(),
        "image_size": list(image_size),
        "frames_used": len(board_points),
        "reprojection_error_px": round(float(error), 4),
        "camera_matrix": camera_matrix.tolist(),
        "distortion": distortion.flatten().tolist(),
        "videos": args.video,
    }

    out = PROJECT_ROOT / "configs" / "calibration" / f"{args.cam}_lens.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        yaml.safe_dump(result, f, sort_keys=False)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
