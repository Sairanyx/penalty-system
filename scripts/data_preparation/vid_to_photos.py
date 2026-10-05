"""
vid_to_photos.py

Extracts frames from videos and saves them as JPEG images.

Input:   data/raw/vids/<camera>/        (cam1..cam4)
Output:  data/raw/photos/<camera>/

Output file name format:
    <video>_f<source frame index>_t<video time in ms>ms.jpg
    e.g. cam1_f000120_t00004000ms.jpg
The time in the name is the position INSIDE the video (not wall-clock),
so frames from different cameras can be aligned later.

Usage (from the project root):
    python scripts/data_preparation/vid_to_photos.py
"""

import logging
import os
import sys
from pathlib import Path

import cv2
from dotenv import load_dotenv

load_dotenv()

# logs 
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("vid_to_photos")

# all paths which we need 
ROOT = Path(__file__).resolve().parents[2]
VIDS_DIR = ROOT / "data" / "raw" / "vids"
PHOTOS_DIR = ROOT / "data" / "raw" / "photos"

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv"}
DEFAULT_FPS = 30.0  # takes this value if nothing in env

def get_frame_rate() -> float:
    """Read FRAME_RATE from .env and validate it."""
    raw = os.getenv("FRAME_RATE", "1")
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"FRAME_RATE must be a number, got '{raw}'")
    if value <= 0:
        raise ValueError(f"FRAME_RATE must be > 0, got {value}")
    return value

def extract_frames(video_path: Path, out_dir: Path, frame_rate: float) -> int:
    """
    Save frames from one video every 1/frame_rate seconds of video time.

    Returns the number of saved frames. Raises RuntimeError if the
    video can't be opened.
    """
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open video: {video_path}")

    try:
        video_fps = cap.get(cv2.CAP_PROP_FPS) or DEFAULT_FPS
        if video_fps <= 0:
            video_fps = DEFAULT_FPS
        log.debug("%s: video fps = %.2f", video_path.name, video_fps)

        interval = 1.0 / frame_rate  # seconds between saved frames
        out_dir.mkdir(parents=True, exist_ok=True)

        saved = 0
        frame_idx = 0
        next_save_time = 0.0

        while True:
            ok, frame = cap.read()
            if not ok:  # end of video (or unreadable frame)
                break

            current_time = frame_idx / video_fps  # seconds

            if current_time >= next_save_time:
                timestamp_ms = int(round(current_time * 1000))
                filename = (
                    f"{video_path.stem}_f{frame_idx:06d}_t{timestamp_ms:08d}ms.jpg"
                )
                if cv2.imwrite(str(out_dir / filename), frame):
                    saved += 1
                else:
                    log.warning("failed to write %s", filename)
                next_save_time += interval

            frame_idx += 1

        return saved
    finally:
        cap.release()  # always free the video, even on errors


def process_camera(cam: str, frame_rate: float) -> tuple[int, int]:
    """Process all videos of one camera. Returns (frames_saved, videos_failed)."""
    in_dir = VIDS_DIR / cam
    out_dir = PHOTOS_DIR / cam

    if not in_dir.is_dir():
        log.warning("[%s] folder not found: %s", cam, in_dir)
        return 0, 0

    videos = sorted(
        p for p in in_dir.iterdir() if p.suffix.lower() in VIDEO_EXTENSIONS
    )
    if not videos:
        log.warning("[%s] no videos found in %s", cam, in_dir)
        return 0, 0

    total, failed = 0, 0
    for video in videos:
        log.info("[%s] processing %s", cam, video.name)
        try:
            count = extract_frames(video, out_dir, frame_rate)
            log.info("[%s] %s -> %d frames", cam, video.name, count)
            total += count
        except Exception:
            # One broken video must not stop the others
            log.exception("[%s] failed on %s", cam, video.name)
            failed += 1
    return total, failed


def main() -> int:
    """Run the extraction for all cameras. Returns the process exit code."""
    try:
        frame_rate = get_frame_rate()
    except ValueError as e:
        log.error("bad config: %s", e)
        return 1

    log.info("Start | FRAME_RATE=%s frame(s)/sec | root=%s", frame_rate, ROOT)

    try:
        for cam in CAMERAS:
            (VIDS_DIR / cam).mkdir(parents=True, exist_ok=True)
    except OSError:
        log.exception("cannot create input folders in %s", VIDS_DIR)
        return 1

    total, failed = 0, 0
    try:
        for cam in CAMERAS:
            saved, bad = process_camera(cam, frame_rate)
            total += saved
            failed += bad
    except KeyboardInterrupt:
        log.warning("interrupted by user")
        return 130
    except Exception:
        log.exception("unexpected error")
        return 1

    log.info("Done | frames saved: %d | videos failed: %d", total, failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

    