"""
This script will play a video of the ChArUco board and will show
the corners it has. Should be run per camera once the videos have
been recorded. The orange dots show every corner that is found so far 
so we can see what parts of the image the board has covered. So essentially
to be used to check calibration videos.

    uv run python scripts/calibration/detect_board.py --video <path or rtsp url>

Keys: space = pause and q = quit
"""

import argparse

import cv2
import numpy as np

from penalty_system.calibration.board import find_corners, load_board, max_corners


def main():
    """Show how many board corners a video or camera sees, to check the board before calibrating."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True, help="video file or rtsp url for the live check")
    args = parser.parse_args()

    board, detector = load_board()
    total = max_corners(board)

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        print(f"Cannot open {args.video}")
        return

    coverage = None  # all corners found so far
    frames = 0
    found = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames += 1

        if coverage is None:
            coverage = np.zeros_like(frame)

        corners, ids = find_corners(detector, frame)
        count = 0 if ids is None else len(ids)

        if count > 0:
            found += 1
            cv2.aruco.drawDetectedCornersCharuco(frame, corners, ids, (0, 255, 0))
            for x, y in corners.reshape(-1, 2):
                cv2.circle(coverage, (int(x), int(y)), 8, (0, 200, 255), -1)

        view = cv2.addWeighted(frame, 1.0, coverage, 0.5, 0)
        text = f"corners {count}/{total}"
        (text_w, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 2, 4)
        x = view.shape[1] - text_w - 30   # image width minus text width minus a margin
        cv2.putText(view, text, (x, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 4)
        cv2.imshow("board", cv2.resize(view, None, fx=0.4, fy=0.4))

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord(" "):
            cv2.waitKey(0)

    cap.release()
    cv2.destroyAllWindows()
    print(f"Board found in {found} of {frames} frames")


if __name__ == "__main__":
    main()