
import argparse
import logging
import os
import sys
from pathlib import Path

import cv2
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from penalty_system import config
from penalty_system.capture import session

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("vid_to_photos")

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv"}

def get_frame_rate(cfg=None) -> float:
    if cfg is not None:
        value = float(cfg.get("frames", {}).get("fps", 6))
    else:
        raw = os.getenv("FRAME_RATE")
        value = float(raw) if raw is not None else 1.0

    if value <= 0:
        raise ValueError(f"FRAME_RATE must be > 0, got {value}")
    return value

def extract_frames(video_path: Path, out_dir: Path, frame_rate: float) -> int:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open video: {video_path}")

    try:
        video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        if video_fps <= 0:
            video_fps = 30.0

        interval = 1.0 / frame_rate
        out_dir.mkdir(parents=True, exist_ok=True)
        saved = 0
        frame_idx = 0
        next_save_time = 0.0

        while True:
            ok, frame = cap.read()
            if not ok:
                break

            current_time = frame_idx / video_fps
            if current_time >= next_save_time:
                timestamp_ms = int(round(current_time * 1000))
                filename = (
                    f"{video_path.stem}_f{frame_idx:06d}_"
                    f"t{timestamp_ms:08d}ms.jpg"
                )
                if cv2.imwrite(str(out_dir / filename), frame):
                    saved += 1
                else:
                    log.warning("failed to write %s", filename)
                next_save_time += interval

            frame_idx += 1

        return saved
    finally:
        cap.release()

def process_session(session_name: str, frame_rate: float) -> tuple[int, int]:
    cfg = config.load_config()
    session_dir = config.raw_dir(cfg) / session_name
    out_root = config.processed_dir(cfg) / session_name

    if not session_dir.is_dir():
        log.error("session folder not found: %s", session_dir)
        return 0, 1

    metadata = session.read_session(session_dir)
    flash_frames = metadata.get("flash_frames") or {}
    skip_after_flash = float(cfg.get("frames", {}).get("skip_after_flash_s", 0))

    total, failed = 0, 0

    for cam in CAMERAS:
        video_path = session_dir / f"{cam}.mp4"
        if not video_path.is_file():
            log.warning("[%s] video not found: %s", cam, video_path)
            continue

        out_dir = out_root / cam
        log.info("[%s] processing %s", cam, video_path.name)

        try:
            cap = cv2.VideoCapture(str(video_path))
            if not cap.isOpened():
                raise RuntimeError(f"cannot open video: {video_path}")

            try:
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                start_frame = max(
                    0,
                    int((flash_frames.get(cam, 0) / fps) + skip_after_flash) * int(fps),
                )
            finally:
                cap.release()

            if start_frame:
                log.info("[%s] skipping frames before frame %d", cam, start_frame)

            count = extract_frames_from_start(
                video_path, out_dir, frame_rate, start_frame
            )
            log.info("[%s] saved %d frames", cam, count)
            total += count
        except Exception:
            log.exception("[%s] failed", cam)
            failed += 1

    log.info("Done | frames saved: %d | videos failed: %d", total, failed)
    return total, failed

def extract_frames_from_start(
    video_path: Path, out_dir: Path, frame_rate: float, start_frame: int
) -> int:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open video: {video_path}")

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        interval_frames = max(1, round(fps / frame_rate))
        out_dir.mkdir(parents=True, exist_ok=True)
        saved = 0

        while True:
            frame_idx = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
            ok, frame = cap.read()
            if not ok:
                break

            if (frame_idx - start_frame) % interval_frames == 0:
                timestamp_ms = int(round(frame_idx / fps * 1000))
                filename = (
                    f"{video_path.stem}_f{frame_idx:06d}_"
                    f"t{timestamp_ms:08d}ms.jpg"
                )
                if cv2.imwrite(str(out_dir / filename), frame):
                    saved += 1

        return saved
    finally:
        cap.release()

def process_legacy(frame_rate: float) -> tuple[int, int]:
    videos_root = ROOT / "data" / "raw" / "vids"
    photos_root = ROOT / "data" / "raw" / "photos"
    total, failed = 0, 0

    for cam in CAMERAS:
        in_dir = videos_root / cam
        videos = sorted(
            p for p in in_dir.glob("*")
            if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS
        ) if in_dir.is_dir() else []

        for video in videos:
            try:
                count = extract_frames(video, photos_root / cam, frame_rate)
                total += count
                log.info("[%s] %s -> %d frames", cam, video.name, count)
            except Exception:
                log.exception("[%s] failed on %s", cam, video.name)
                failed += 1

    log.info("Done | frames saved: %d | videos failed: %d", total, failed)
    return total, failed

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", help="process a session from data/raw")
    args = parser.parse_args()

    try:
        cfg = config.load_config() if args.session else None
        frame_rate = get_frame_rate(cfg)
    except (ValueError, KeyError) as exc:
        log.error("bad config: %s", exc)
        return 1

    log.info("Start | FRAME_RATE=%s | root=%s", frame_rate, ROOT)

    if args.session:
        _, failed = process_session(args.session, frame_rate)
    else:
        _, failed = process_legacy(frame_rate)

    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())