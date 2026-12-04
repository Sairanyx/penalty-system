"""
Interactive OpenCV tools for the flash step:
  edit_flash()   - every camera has its OWN frame position; pick the flash frame per camera
  verify_flash() - grid (flash-1 | flash | flash+1) for each camera, confirm or go back
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

TILE_W, TILE_H = 640, 360
SMALL_W, SMALL_H = 320, 180
ENTER = (10, 13)
FONT = cv2.FONT_HERSHEY_SIMPLEX

# the track's colours, in OpenCV's order: blue, green, red
WHITE = (255, 255, 255)
ORANGE = (92, 140, 243)        # the orange tape, #F38C5C
DARK = (44, 44, 43)            # the dark mats, #2B2C2C
GREY = (104, 104, 100)         # the grey mats, #646868
RED = (70, 70, 220)            # only for "not marked"


def _text(img, text, x, y, colour=WHITE, size=0.7):
    """Text on a dark box, so it can be read on top of any camera picture."""
    if text == "":
        return
    (w, h), base = cv2.getTextSize(text, FONT, size, 2)
    cv2.rectangle(img, (x - 6, y - h - 8), (x + w + 6, y + base + 4), DARK, -1)
    cv2.putText(img, text, (x, y), FONT, size, colour, 2, cv2.LINE_AA)


def _blank(w: int = TILE_W, h: int = TILE_H):
    """Black placeholder image of size w x h."""
    return np.zeros((h, w, 3), np.uint8)


class _Cam:
    """One opened video with frame-by-frame reading that avoids unneeded seeks."""
    def __init__(self, path: Path):
        self.cap = cv2.VideoCapture(str(path))
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open {path}")
        self.length = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self._pos = -1

    def read(self, n: int, w: int, h: int):
        """Return frame n (clamped to the video) resized to w x h, or a black image if it can't be read."""
        n = max(0, min(self.length - 1, n))
        if self._pos != n:                      # sequential reads need no seek
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, n)
        ok, f = self.cap.read()
        self._pos = n + 1
        return cv2.resize(f, (w, h)) if ok else _blank(w, h)

    def release(self):
        """Close the video."""
        self.cap.release()


def _close(objs, window):
    """Release all _Cam objects in the dict and close the OpenCV window."""
    for o in objs.values():
        o.release()
    cv2.destroyWindow(window)
    cv2.waitKey(1)


def edit_flash(sdir: Path, cams: list[str], start: dict[str, int] | None = None,
               preset: dict[str, int] | None = None, candidates: dict[str, list[int]] | None = None,
               active: str | None = None) -> dict[str, int] | None:
    """Pick the flash frame for each camera independently.

    start      initial frame position per camera (default 0)
    preset     frames already considered correct (shown as FLASH=..; no need to mark again)
    candidates auto-detected candidate frames per camera (jump with n / p)
    Returns {cam: frame} when confirmed with Enter, or None if cancelled.

    Keys: 1-4 = active camera | a/d = -1/+1 | s/w = -10/+10 | n/p = next/prev candidate
          f = mark current frame as flash | Enter = confirm (all cameras must be marked) | x = cancel
    """
    cams = list(cams)[:4]
    start, preset, candidates = start or {}, preset or {}, candidates or {}
    objs = {c: _Cam(sdir / f"{c}.mp4") for c in cams}
    pos = {c: start.get(c, preset.get(c, 0)) for c in cams}
    mark = {c: preset.get(c) for c in cams}
    act = active if active in cams else cams[0]
    cache: dict[str, tuple[int, np.ndarray]] = {}
    status = ""
    win = "Pick flash frames"

    def tile(c):
        """Return a copy of camera c's tile at its current position, re-reading only when it changed."""
        if c not in cache or cache[c][0] != pos[c]:
            cache[c] = (pos[c], objs[c].read(pos[c], TILE_W, TILE_H))
        return cache[c][1].copy()

    def render():
        """Draw the 2x2 grid with labels, flash marks, the active-camera border and the help/status lines."""
        tiles = []
        for i, c in enumerate(cams):
            t = tile(c)
            here = mark[c] is not None and mark[c] == pos[c]
            label = f"[{i + 1}] {c}  frame {pos[c]}/{objs[c].length - 1}"
            _text(t, label, 14, 30)
            if mark[c] is not None:
                _text(t, f"FLASH = {mark[c]}" + ("  (this frame)" if here else ""), 14, 66, ORANGE)
            else:
                _text(t, "not marked", 14, 66, RED)
            if c == act:
                cv2.rectangle(t, (0, 0), (TILE_W - 1, TILE_H - 1), ORANGE, 5)      # the camera you are moving
            elif here:
                cv2.rectangle(t, (0, 0), (TILE_W - 1, TILE_H - 1), GREY, 3)
            tiles.append(t)
        while len(tiles) < 4:
            tiles.append(_blank())
        grid = np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:4])])
        _text(grid, "1-4 cam | a/d +-1 | s/w +-10 | n/p candidates | f = mark flash | Enter = confirm | x = cancel",
              14, grid.shape[0] - 44, WHITE, 0.55)
        _text(grid, status, 14, grid.shape[0] - 14, ORANGE, 0.6)
        cv2.imshow(win, grid)

    result = None
    try:
        while True:
            render()
            status = ""
            k = cv2.waitKey(0) & 0xFF
            last = objs[act].length - 1
            if k in (ord("x"), 27):
                break
            elif k in ENTER:
                missing = [c for c in cams if mark[c] is None]
                if missing:
                    status = "Mark (f) first: " + ", ".join(missing)
                    continue
                result = dict(mark)
                break
            elif ord("1") <= k < ord("1") + len(cams):
                act = cams[k - ord("1")]
            elif k == ord("d"):
                pos[act] = min(last, pos[act] + 1)
            elif k == ord("a"):
                pos[act] = max(0, pos[act] - 1)
            elif k == ord("w"):
                pos[act] = min(last, pos[act] + 10)
            elif k == ord("s"):
                pos[act] = max(0, pos[act] - 10)
            elif k in (ord("n"), ord("p")):
                cand = sorted(candidates.get(act, []))
                if not cand:
                    status = f"{act}: no candidates"
                elif k == ord("n"):
                    pos[act] = next((x for x in cand if x > pos[act]), cand[0])
                else:
                    pos[act] = next((x for x in reversed(cand) if x < pos[act]), cand[-1])
            elif k == ord("f"):
                mark[act] = pos[act]
    finally:
        _close(objs, win)
    return result


def verify_flash(sdir: Path, frames: dict[str, int], offsets=(-1, 0, 1)) -> str:
    """Show flash-1 | flash | flash+1 for every camera and ask what to do.

    Returns "ok", "edit" (all cameras), "edit:<cam>", "playback" or "quit".
    Keys: y/Enter = OK | e = edit all | 1-4 = redo that camera | p = playback | x = quit
    """
    cams = sorted(frames)[:4]
    objs = {c: _Cam(sdir / f"{c}.mp4") for c in cams}
    win = "Verify flash"
    try:
        rows = []
        for i, c in enumerate(cams):
            tiles = []
            for o in offsets:
                n = frames[c] + o
                t = objs[c].read(n, SMALL_W, SMALL_H) if n >= 0 else _blank(SMALL_W, SMALL_H)
                label = f"[{i + 1}] {c} {n}" + ("  <FLASH" if o == 0 else "")
                if o == 0:
                    _text(t, label, 10, 24, ORANGE, 0.55)          # the flash frame
                else:
                    _text(t, label, 10, 24, WHITE, 0.55)
                tiles.append(t)
            rows.append(np.hstack(tiles))
        grid = np.vstack(rows)
        bar = _blank(grid.shape[1], 40)
        bar[:] = DARK
        _text(bar, "y/Enter = OK | e = edit all | 1-4 = redo camera | p = playback | x = quit", 10, 26, WHITE, 0.55)
        cv2.imshow(win, np.vstack([grid, bar]))
        while True:
            k = cv2.waitKey(0) & 0xFF
            if k in ENTER or k == ord("y"):
                return "ok"
            if k == ord("e"):
                return "edit"
            if k == ord("p"):
                return "playback"
            if k in (ord("x"), 27):
                return "quit"
            if ord("1") <= k < ord("1") + len(cams):
                return f"edit:{cams[k - ord('1')]}"
    finally:
        _close(objs, win)