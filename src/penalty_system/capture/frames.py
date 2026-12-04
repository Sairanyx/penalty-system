"""Extract frames from a raw video for annotation / detection."""

import logging
from pathlib import Path
import cv2
from tqdm import tqdm

log = logging.getLogger("frames")

def extract_frames(video_path: Path, out_dir: Path, fps: float, *, fmt: str = "jpg",
                   jpeg_quality: int = 95, png_compression: int = 3,
                   flash_ms: float | None = None, skip_after_s: float = 0.0,
                   overwrite: bool = False) -> list[dict]:
    """Save a frame every 1/fps seconds, at the ORIGINAL resolution, untouched.

    With flash_ms, sampling happens at flash_ms + skip_after_s + k/fps, so every
    camera is sampled at the same real moments.
    File name: <cam>_f<frame index>_t<video ms>ms.<ext>
    Returns one dict per frame (cam, frame_idx, video_ms, flash_rel_ms, filename).
    """
    params = ([cv2.IMWRITE_JPEG_QUALITY, int(jpeg_quality)] if fmt == "jpg"
              else [cv2.IMWRITE_PNG_COMPRESSION, int(png_compression)])
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open video: {video_path}")
    interval = 1000.0 / fps
    next_ms = (flash_ms or 0.0) + skip_after_s * 1000.0
    rows = []
    try:
        vfps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        out_dir.mkdir(parents=True, exist_ok=True)
        idx = -1
        bar = tqdm(total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), desc=f"  Frames {video_path.stem}", unit="frame", ncols=70)
        while cap.grab():               
            idx += 1
            bar.update(1)
            t = cap.get(cv2.CAP_PROP_POS_MSEC)
            if t <= 0 and idx > 0:
                t = idx / vfps * 1000.0
            if t + 1e-6 < next_ms:
                continue
            next_ms += (int((t - next_ms) // interval) + 1) * interval  
            name = f"{video_path.stem}_f{idx:06d}_t{int(round(t)):08d}ms.{fmt}"
            path = out_dir / name
            if overwrite or not path.exists():
                ok, frame = cap.retrieve()
                if not ok or not cv2.imwrite(str(path), frame, params):
                    log.warning("failed to write %s", name)
                    continue
            rows.append({"cam": video_path.stem, "frame_idx": idx, "video_ms": int(round(t)),
                         "flash_rel_ms": int(round(t - flash_ms)) if flash_ms is not None else "",
                         "filename": name})
        bar.close()
        return rows
    finally:
        cap.release()
