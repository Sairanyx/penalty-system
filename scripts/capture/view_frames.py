"""
Look at the SAME frame number in all 4 cameras (no sync). Use it to find the
flash by hand when find_flash.py is unsure; then save with
    find_flash.py --session ... --set cam1=<frame> cam2=<frame> ...
Replaces the old view_frames.py.

    python scripts/capture/view_frames.py --session 2026-10-12_s01 --frame 50

Keys: a/d = -1/+1 frame, s/w = -10/+10, x = quit
"""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from penalty_system import config

TILE_W, TILE_H = 640, 360


def main() -> int:
    """Open a 2x2 viewer of the same frame number across all cam*.mp4 in a session.

    Step through with the keys listed in the module docstring. Returns 0 on exit.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--frame", type=int, default=0)
    args = ap.parse_args()

    sdir = config.raw_dir(config.load_config()) / args.session
    paths = sorted(sdir.glob("cam*.mp4"))
    if not paths:
        sys.exit(f"No cam*.mp4 in {sdir}")
    caps = [cv2.VideoCapture(str(p)) for p in paths]

    def show(n):
        """Draw frame n of every camera into one tiled window, labelled with camera and frame number."""
        tiles = []
        for p, cap in zip(paths, caps):
            cap.set(cv2.CAP_PROP_POS_FRAMES, n)
            ok, f = cap.read()
            tile = cv2.resize(f, (TILE_W, TILE_H)) if ok else np.zeros((TILE_H, TILE_W, 3), np.uint8)
            cv2.putText(tile, f"{p.stem}  frame {n}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            tiles.append(tile)
        while len(tiles) < 4:
            tiles.append(np.zeros((TILE_H, TILE_W, 3), np.uint8))
        cv2.imshow("frames", np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:4])]))

    n = max(0, args.frame)
    show(n)
    while True:
        k = cv2.waitKey(0) & 0xFF
        if k == ord("x"): break
        elif k == ord("d"): n += 1
        elif k == ord("a"): n = max(0, n - 1)
        elif k == ord("w"): n += 10
        elif k == ord("s"): n = max(0, n - 10)
        show(n)
    for c in caps:
        c.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())
