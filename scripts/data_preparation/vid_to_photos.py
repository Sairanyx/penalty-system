"""
Raw session videos -> frames for annotation, all cameras aligned on the flash.

    uv run python scripts/data_preparation/vid_to_photos.py --session 2026-10-13_s01_track2
    uv run python scripts/data_preparation/vid_to_photos.py --session ... --fps 5 --overwrite

Output: data/processed/<session>/training/all/<cam>/<cam>_f<frame>_t<ms>ms.jpg + frames_index.csv
Needs flash_ms in session.yaml, so run find_flash.py first.
"""

import argparse
import csv
import logging
import os
import sys
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from penalty_system import config
from penalty_system.capture import session
from penalty_system.capture.frames import extract_frames

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s | %(levelname)-7s | %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("vid_to_photos")


def main() -> int:
    """Extract frames from every cam*.mp4 in a session, aligned on the flash, and write an index CSV.

    Returns 0 on success, 1 if videos or flash times are missing.
    """
    cfg = config.load_config()
    fc = cfg["frames"]

    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--fps", type=float, default=fc["fps"], help="frames to save per second, per camera")
    ap.add_argument("--format", choices=["jpg", "png"], default=fc["format"])
    ap.add_argument("--no-align", action="store_true", help="ignore the flash, start at the beginning")
    ap.add_argument("--overwrite", action="store_true", help="write frames again even if they exist")
    args = ap.parse_args()

    sdir = config.raw_dir(cfg) / args.session
    out_root = config.processed_dir(cfg) / args.session / "training" / "all"
    videos = sorted(sdir.glob("cam*.mp4"))
    if not videos:
        log.error("no cam*.mp4 in %s", sdir)
        return 1

    # the flash time of every camera, written by find_flash.py
    flash_ms = session.read_session(sdir).get("flash_ms") or {}
    if not args.no_align:
        missing = [v.stem for v in videos if v.stem not in flash_ms]
        if missing:
            log.error("no flash for %s in session.yaml. Run find_flash.py first (or use --no-align)",
                      ", ".join(missing))
            return 1

    rows = []
    for v in videos:
        cam = v.stem
        log.info("[%s] extracting at %.1f fps ...", cam, args.fps)
        cam_rows = extract_frames(
            v, out_root / cam, args.fps,
            fmt=args.format,
            jpeg_quality=fc["jpeg_quality"],
            png_compression=fc["png_compression"],
            flash_ms=None if args.no_align else flash_ms[cam],
            skip_after_s=0 if args.no_align else fc["skip_after_flash_s"],
            overwrite=args.overwrite,
        )
        log.info("[%s] %d frames", cam, len(cam_rows))
        rows += cam_rows

    # one line per saved frame: which camera, which frame, time since the flash
    index = out_root / "frames_index.csv"
    with open(index, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["cam", "frame_idx", "video_ms", "flash_rel_ms", "filename"])
        writer.writeheader()
        writer.writerows(rows)

    # keep the session info next to the images, plus how they were extracted
    shutil.copy(sdir / "session.yaml", out_root / "session.yaml")
    with open(out_root / "extraction.yaml", "w") as f:
        f.write(f"fps: {args.fps}\nformat: {args.format}\naligned_on_flash: {not args.no_align}\n"
            f"skip_after_flash_s: {0 if args.no_align else fc['skip_after_flash_s']}\nframes: {len(rows)}\n")
    log.info("Done: %d frames, index in %s", len(rows), index)
    return 0


if __name__ == "__main__":
    sys.exit(main())
