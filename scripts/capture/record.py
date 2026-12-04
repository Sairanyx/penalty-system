"""
Record all 4 cameras at once (RTSP + ffmpeg, no re-encoding).
Replaces rc_cams.py.

    python scripts/capture/record.py
    python scripts/capture/record.py --notes "5 laps" --duration 300

Do the sync flash right after the start, drive, press Enter to stop.
Result: data/raw/<date>_sNN/cam1..4.mp4 + session.yaml
"""

import argparse
import logging
import os
import sys
import threading
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from penalty_system import config
from penalty_system.capture import session
from penalty_system.capture.recorder import CameraRecorder, iso, video_info, wait_for_data

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s | %(levelname)-7s | %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("record")


def main() -> int:
    """Record all cameras in parallel until Enter, Ctrl+C or --duration, then write session.yaml.

    Returns 0 if every camera was saved cleanly, 1 on any error.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="", help="optional suffix for the session folder")
    ap.add_argument("--notes", default="", help="what is recorded")
    ap.add_argument("--duration", type=float, help="stop automatically after N seconds")
    ap.add_argument("--cams", nargs="+", help="only these cameras, e.g. cam1 cam2")
    ap.add_argument("--dry-run", action="store_true", help="print the ffmpeg commands and exit")
    args = ap.parse_args()

    cfg = config.load_config()
    try:
        urls = config.camera_urls(cfg, args.cams)
    except RuntimeError as e:
        log.error("%s", e)
        return 1

    raw = config.raw_dir(cfg)
    name = session.next_session_name(raw, args.name)
    sdir = raw / name
    recorders = [CameraRecorder(c, u, sdir, cfg["recording"]) for c, u in urls.items()]

    if args.dry_run:
        for r in recorders:
            print(" ".join(a if "@" not in a else "rtsp://***@" + a.split("@")[1] for a in r.command()))
        return 0

    sdir.mkdir(parents=True)
    log.info("Session: %s", name)
    for r in recorders:
        r.start()
    log.info("Connecting to %d cameras...", len(recorders))
    failed = wait_for_data(recorders, cfg["recording"].get("start_timeout_s", 30))
    if failed:
        for r in failed:
            log.error("[%s] no data from the camera (wrong IP / password / cable / camera off?)\n%s",
                      r.cam_id, r.log_tail())
        for r in recorders:
            r.request_stop()
        for r in recorders:
            r.wait()
        log.error("Aborted, nothing to keep in %s", sdir)
        return 1

    stop = threading.Event()

    def wait_for_enter():
        """Block on stdin in a background thread and set `stop` when Enter is pressed."""
        try:
            input()
        except EOFError:
            return      # no keyboard, e.g. started from another program: stop with --duration or Ctrl+C
        stop.set()

    threading.Thread(target=wait_for_enter, daemon=True).start()
    log.info("RECORDING %d cameras. Do the sync flash now. Press Enter to stop%s.", len(recorders),
             f" (auto-stop in {args.duration:.0f}s)" if args.duration else "")

    t0, warned = time.time(), set()
    try:
        while not stop.is_set() and not (args.duration and time.time() - t0 >= args.duration):
            for r in recorders:
                if not r.alive() and r.cam_id not in warned:
                    warned.add(r.cam_id)
                    log.error("[%s] stopped unexpectedly:\n%s", r.cam_id, r.log_tail())
            time.sleep(0.5)
    except KeyboardInterrupt:
        log.warning("Ctrl+C - stopping cleanly")

    log.info("Stopping...")
    for r in recorders:
        r.request_stop()
    for r in recorders:
        r.wait()

    ok_all, video = True, {}
    for r in recorders:
        if r.remux():
            video[r.cam_id] = {k: v for k, v in video_info(str(r.mp4), cfg["recording"]["ffprobe"]).items() if v}
            log.info("[%s] %s", r.cam_id, video[r.cam_id])
        else:
            ok_all = False

    session.write_session(sdir, {
        "date": date.today().isoformat(),
        "notes": args.notes,
        "cameras": {r.cam_id: cfg["cameras"][r.cam_id]["ip"] for r in recorders},
        "stream": cfg["camera"]["stream"],
        "ffmpeg_start": {r.cam_id: iso(r.start_wall) for r in recorders},
        "ffmpeg_stop": {r.cam_id: iso(r.stop_wall) for r in recorders},
        "video": video,
        "flash_frames": None,    # filled by find_flash.py
        "flash_ms": None,
    })
    log.info("Saved to %s", sdir)
    log.info("Next: python scripts/capture/find_flash.py --session %s", name)
    return 0 if ok_all else 1

if __name__ == "__main__":
    sys.exit(main())
