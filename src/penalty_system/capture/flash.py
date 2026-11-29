"""Find the sync flash in a video. Frame indices are 0-based (as in CAP_PROP_POS_FRAMES).

mode "torch" (default): a phone torch / lamp switched on in view. Looks for a
    compact blob of NEW very bright pixels (much brighter than the last few
    frames and at least `bright_level`). People walking around do not make this.
mode "lights": the whole room gets brighter. Looks for the share of pixels that
    got brighter by more than `rise` compared to the previous frame.
"""

import cv2
import numpy as np
from tqdm import tqdm

_KERNEL = np.ones((3, 3), np.uint8)

def _scores(video_path, window_s: float, mode: str, rise: int, bright_level: int):
    """Score every frame in the first window_s seconds for how flash-like it looks.

    Returns (scores, times_ms, fps, frames_read). Score is the share of the image (0..1)
    that is a new bright blob ("torch") or the mean brightness rise ("lights").
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {video_path}")
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        limit = int(window_s * fps)
        line = int(str(video_path.stem)[-1]) - 1        # cam1 -> line 0, cam2 -> line 1 ...
        frames_in_video = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        bar = tqdm(total=min(limit, frames_in_video), desc=f"  Flash {video_path.stem}", unit="frame", position=line, ncols=70)
        hist, scores, times = [], [], []
        idx = 0
        while idx < limit:
            ok, frame = cap.read()
            if not ok:
                break
            g = cv2.cvtColor(cv2.resize(frame, (448, 256), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
            t = cap.get(cv2.CAP_PROP_POS_MSEC)
            if t <= 0 and idx > 0:
                t = idx / fps * 1000.0
            s = 0.0
            if mode == "lights":
                if hist:
                    s = float(g.mean() - hist[-1].mean())   # how much brighter the whole image got
            elif len(hist) >= 5:
                ref = np.max(hist[-5:-1], axis=0).astype(np.int16)   
                m = ((g.astype(np.int16) - ref) > rise) & (g >= bright_level)
                m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, _KERNEL)
                n, _, stats, _ = cv2.connectedComponentsWithStats(m)
                s = float(stats[1:, cv2.CC_STAT_AREA].max()) / g.size if n > 1 else 0.0
            hist.append(g)
            if len(hist) > 6:
                hist.pop(0)
            scores.append(s)
            times.append(t)
            idx += 1
            bar.update(1)
        bar.close()
        return scores, times, fps, idx
    finally:
        cap.release()

def find_flash(video_path, window_s: float = 90.0, mode: str = "torch", rise: int = 50,
               bright_level: int = 225, top: int = 3) -> dict:
    """Returns {"candidates": [{"frame", "ms", "score"}, ...] best first, "frames_read": n}.

    One candidate per event (the first frame of it). score = share of the image (0..1).
    """
    scores, times, fps, n = _scores(video_path, window_s, mode, rise, bright_level)
    picked = []
    for i in np.argsort(scores)[::-1]:
        i = int(i)
        if scores[i] <= 0 or len(picked) >= top:
            break
        if any(abs(i - c["frame"]) <= int(fps) for c in picked):    
            continue
        while i > 0 and scores[i - 1] >= 0.5 * scores[i]:           
            i -= 1
        picked.append({"frame": i, "ms": int(round(times[i])), "score": round(scores[i], 5)})
    return {"candidates": picked, "frames_read": n}

def frame_time_ms(video_path, frame: int) -> int:
    """Time of a frame in ms, read from the start of the video like detect_car.py does.
    Jumping straight to the frame gives a wrong time, because our videos have a changing frame rate."""
    cap = cv2.VideoCapture(str(video_path))
    for _ in range(frame + 1):
        if not cap.grab():
            cap.release()
            raise RuntimeError(f"cannot read frame {frame} of {video_path}")
    time_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
    cap.release()
    return int(round(time_ms))
