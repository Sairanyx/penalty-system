"""
Play all 4 cameras side by side, aligned on the flash (t = 0 is the flash).
Replaces the old playback.py; the flash frames are read from session.yaml.

    python scripts/capture/playback.py --session 2026-10-12_s01

Keys: a/d = -1/+1 frame, s/w = -10/+10, space = play/pause, x = quit
"""

import argparse
import sys
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from penalty_system import config
from penalty_system.capture import session

TILE_W, TILE_H = 640, 360

def main() -> int:
    """Play all cameras in a 2x2 grid, aligned on the flash frames from session.yaml (t = 0 is the flash).

    Keys are listed in the module docstring. Returns 0 on exit.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    args = ap.parse_args()

    sdir = config.raw_dir(config.load_config()) / args.session
    flash = (session.read_session(sdir).get("flash_frames")) or {}
    cams = sorted(flash)
    if not cams:
        sys.exit("No flash_frames in session.yaml - run find_flash.py first")

    caps = {c: cv2.VideoCapture(str(sdir / f"{c}.mp4")) for c in cams}
    for c, cap in caps.items():
        if not cap.isOpened():
            sys.exit(f"Cannot open {c}.mp4")
    length = {c: int(caps[c].get(cv2.CAP_PROP_FRAME_COUNT)) for c in cams}
    pos = {c: -0 for c in cams}     

    t_min = -min(flash[c] for c in cams)
    t_max = min(length[c] - 1 - flash[c] for c in cams)

    def frame(c, idx):
        """Return frame idx of camera c, resized to a tile (black if past the end).

        Reads forward from the current position and reopens the video when going back,
        because seeking with CAP_PROP_POS_FRAMES is not frame-exact here.
        """
        # jumping with CAP_PROP_POS_FRAMES is not frame-exact in these recordings,
        # so read forward from where we are (or start over when going back)
        if idx < pos[c]:
            caps[c].release()
            caps[c] = cv2.VideoCapture(str(sdir / f"{c}.mp4"))
            pos[c] = 0
        while pos[c] < idx:
            caps[c].grab()              # skip a frame without converting it
            pos[c] += 1
        ok, f = caps[c].read()
        pos[c] = idx + 1
        return cv2.resize(f, (TILE_W, TILE_H)) if ok else np.zeros((TILE_H, TILE_W, 3), np.uint8)


    def show(t):
        """Draw the 2x2 grid for t frames from the flash, with camera and frame labels."""
        tiles = []
        for c in cams:
            tile = frame(c, flash[c] + t)
            cv2.putText(tile, f"{c}  frame {flash[c] + t}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            tiles.append(tile)
        while len(tiles) < 4:
            tiles.append(np.zeros((TILE_H, TILE_W, 3), np.uint8))
        grid = np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:4])])
        cv2.putText(grid, f"t = {t:+d} frames from flash   (a/d +-1, s/w +-10, space play, x quit)",
                    (10, grid.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.imshow("Playback", grid)

    t, playing = 0, False
    show(t)
    while True:
        k = cv2.waitKey(30 if playing else 0) & 0xFF
        if k == ord("x"):
            break
        elif k == ord("d"): t += 1
        elif k == ord("a"): t -= 1
        elif k == ord("w"): t += 10
        elif k == ord("s"): t -= 10
        elif k == ord(" "): playing = not playing
        elif k == 255 and playing: t += 1
        elif k == 255: continue
        t = max(t_min, min(t_max, t))
        if t == t_max: playing = False
        show(t)

    for cap in caps.values():
        cap.release()
    cv2.destroyAllWindows()
    return 0

if __name__ == "__main__":
    sys.exit(main())
