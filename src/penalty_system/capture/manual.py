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


def _blank(w: int = TILE_W, h: int = TILE_H):
    return np.zeros((h, w, 3), np.uint8)


class _Cam:
    def __init__(self, path: Path):
        self.cap = cv2.VideoCapture(str(path))
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open {path}")
        self.length = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self._pos = -1

    def read(self, n: int, w: int, h: int):
        n = max(0, min(self.length - 1, n))
        if self._pos != n:                      # sequential reads need no seek
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, n)
        ok, f = self.cap.read()
        self._pos = n + 1
        return cv2.resize(f, (w, h)) if ok else _blank(w, h)

    def release(self):
        self.cap.release()


def _close(objs, window):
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
        if c not in cache or cache[c][0] != pos[c]:
            cache[c] = (pos[c], objs[c].read(pos[c], TILE_W, TILE_H))
        return cache[c][1].copy()

    def render():
        tiles = []
        for i, c in enumerate(cams):
            t = tile(c)
            here = mark[c] is not None and mark[c] == pos[c]
            label = f"[{i + 1}] {c}  frame {pos[c]}/{objs[c].length - 1}"
            cv2.putText(t, label, (10, 25), FONT, 0.7, (0, 255, 0), 2)
            if mark[c] is not None:
                cv2.putText(t, f"FLASH = {mark[c]}" + ("  (this frame)" if here else ""),
                            (10, 55), FONT, 0.7, (0, 200, 255), 2)
            else:
                cv2.putText(t, "not marked", (10, 55), FONT, 0.7, (0, 0, 255), 2)
            if c == act:
                cv2.rectangle(t, (0, 0), (TILE_W - 1, TILE_H - 1), (0, 255, 255), 5)
            elif here:
                cv2.rectangle(t, (0, 0), (TILE_W - 1, TILE_H - 1), (0, 200, 0), 3)
            tiles.append(t)
        while len(tiles) < 4:
            tiles.append(_blank())
        grid = np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:4])])
        cv2.putText(grid, "1-4 cam | a/d +-1 | s/w +-10 | n/p candidates | f = mark flash | Enter = confirm | x = cancel",
                    (10, grid.shape[0] - 38), FONT, 0.55, (0, 255, 255), 2)
        cv2.putText(grid, status, (10, grid.shape[0] - 12), FONT, 0.6, (0, 0, 255), 2)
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
                cv2.putText(t, label, (6, 20), FONT, 0.55, (0, 255, 0) if o == 0 else (200, 200, 200), 2)
                tiles.append(t)
            rows.append(np.hstack(tiles))
        grid = np.vstack(rows)
        bar = _blank(grid.shape[1], 40)
        cv2.putText(bar, "y/Enter = OK | e = edit all | 1-4 = redo camera | p = playback | x = quit",
                    (8, 26), FONT, 0.55, (0, 255, 255), 2)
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