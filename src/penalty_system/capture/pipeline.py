"""
Reusable steps of the capture pipeline: record -> detect flash -> save -> sanity check.
Used by scripts/capture/run.py. Same logic as record.py / find_flash.py, but as functions.
"""

from __future__ import annotations

import logging
import os
import shutil
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

from penalty_system import config
from penalty_system.capture import session
from penalty_system.capture.flash import find_flash, frame_time_ms
from penalty_system.capture.recorder import CameraRecorder, iso, video_info, wait_for_data

log = logging.getLogger("pipeline")


def _enter_pressed() -> bool:
    """Non-blocking check for Enter (no stray input() thread left behind after auto-stop)."""
    if not sys.stdin or not sys.stdin.isatty():
        return False    # no keyboard, e.g. started from another program: stop with --duration or Ctrl+C
    if os.name == "nt":
        import msvcrt
        while msvcrt.kbhit():
            if msvcrt.getwch() in ("\r", "\n"):
                return True
        return False
    import select
    r, _, _ = select.select([sys.stdin], [], [], 0)
    if r:
        sys.stdin.readline()
        return True
    return False


def camera_urls(cfg, cams: list[str] | None = None) -> dict[str, str]:
    """RTSP urls {cam: url}. Uses config.camera_urls if it exists, else builds them from the config:
    rtsp://<user>:<password>@<ip>:<port>/<stream>

    Password: environment variable named in camera.password_env (default CAMERA_PASSWORD; .env is
    loaded if python-dotenv is installed). If password_env is not a valid variable name (e.g. the
    password itself was written there) it is used as the password, with a warning.
    """
    fn = getattr(config, "camera_urls", None)
    if fn:
        return fn(cfg, cams)

    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    c = cfg["camera"]
    env_name = c.get("password_env") or "CAMERA_PASSWORD"
    pw = os.getenv(env_name) or os.getenv("CAMERA_PASSWORD")
    if not pw:
        if env_name.isidentifier():
            raise RuntimeError(f"Camera password not set: put {env_name}=... in .env (or the environment)")
        log.warning("camera.password_env looks like a password, not a variable name - using it as the "
                    "password. Better: set CAMERA_PASSWORD in .env and password_env: CAMERA_PASSWORD")
        pw = env_name

    all_cams = cfg["cameras"]
    names = cams or sorted(all_cams)
    unknown = [n for n in names if n not in all_cams]
    if unknown:
        raise RuntimeError(f"Unknown cameras: {', '.join(unknown)} (config has: {', '.join(sorted(all_cams))})")
    auth = f"{quote(str(c['user']), safe='')}:{quote(pw, safe='')}"
    return {n: f"rtsp://{auth}@{all_cams[n]['ip']}:{c.get('port', 554)}/{c['stream']}" for n in names}


def record_session(cfg, suffix: str = "", notes: str = "", duration: float | None = None,
                   cams: list[str] | None = None, folder: str = "") -> tuple[Path | None, bool]:
    """Record all cameras. Returns (session_dir, all_ok). session_dir is None if aborted."""
    try:
        urls = camera_urls(cfg, cams)
    except RuntimeError as e:
        log.error("%s", e)
        return None, False

    raw = config.raw_dir(cfg)
    name = folder or session.next_session_name(raw, suffix)
    sdir = raw / name
    if sdir.exists():
        log.error("Folder already exists: %s (pick another --folder name)", sdir)
        return None, False
    recorders = [CameraRecorder(c, u, sdir, cfg["recording"]) for c, u in urls.items()]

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
        return None, False

    log.info("RECORDING %d cameras. Do the sync flash now. Press Enter to stop%s.", len(recorders),
             f" (auto-stop in {duration:.0f}s)" if duration else "")

    t0, warned = time.time(), set()
    try:
        while not _enter_pressed() and not (duration and time.time() - t0 >= duration):
            for r in recorders:
                if not r.alive() and r.cam_id not in warned:
                    warned.add(r.cam_id)
                    log.error("[%s] stopped unexpectedly:\n%s", r.cam_id, r.log_tail())
            time.sleep(0.3)
    except KeyboardInterrupt:
        log.warning("Ctrl+C - stopping cleanly")
    log.info("Recorded for %.1f s", time.time() - t0)
    log.info("Stopping...\n")
    for r in recorders:
        r.request_stop()
    for r in recorders:
        r.wait()

    ok_all, video = True, {}
    for r in recorders:
        if r.remux():
            video[r.cam_id] = {k: v for k, v in video_info(str(r.mp4), cfg["recording"]["ffprobe"]).items() if v}
            info = video[r.cam_id]
            log.info("%s   %s x %s   %.1f fps   %.1f s", r.cam_id, info["width"], info["height"], info["fps"], info["duration_s"])
        else:
            ok_all = False

    session.write_session(sdir, {
        "date": date.today().isoformat(),
        "notes": notes,
        "cameras": {r.cam_id: cfg["cameras"][r.cam_id]["ip"] for r in recorders},
        "stream": cfg["camera"]["stream"],
        "ffmpeg_start": {r.cam_id: iso(r.start_wall) for r in recorders},
        "ffmpeg_stop": {r.cam_id: iso(r.stop_wall) for r in recorders},
        "video": video,
        "flash_frames": None,
        "flash_ms": None,
    })
    log.info("Saved to %s\n", sdir)
    return sdir, ok_all


def detect_flash(cfg, sdir: Path, window: float | None = None, mode: str | None = None):
    """Auto-detect the flash in every cam*.mp4.

    Returns (sure, candidates):
      sure       {cam: frame}            cameras where the detector is confident
      candidates {cam: [ {frame, ms, score}, ... ]}   all candidates, best first (may be empty)
    """
    fc = cfg["flash"]
    window = window or fc["search_window_s"]
    mode = mode or fc["mode"]
    videos = sorted(sdir.glob("cam*.mp4"))
    with ThreadPoolExecutor(len(videos)) as ex:
        results = list(ex.map(
            lambda v: find_flash(v, window, mode, fc["rise_threshold"], fc["bright_level"]), videos))

    sure, cands = {}, {}
    for v, r in zip(videos, results):
        c = r["candidates"]
        cands[v.stem] = c
        if c and (len(c) == 1 or c[0]["score"] >= fc["min_ratio"] * c[1]["score"]):
            sure[v.stem] = c[0]["frame"]
    return sure, cands


def save_flash(sdir: Path, frames: dict[str, int]) -> dict[str, int]:
    """Merge frames into session.yaml (flash_frames + flash_ms)."""
    meta = session.read_session(sdir)
    ff = dict(meta.get("flash_frames") or {})
    fm = dict(meta.get("flash_ms") or {})
    for cam, fr in frames.items():
        ff[cam] = int(fr)
        fm[cam] = frame_time_ms(sdir / f"{cam}.mp4", int(fr))
    session.update_session(sdir, flash_frames=ff, flash_ms=fm)
    return ff


def check_sync(sdir: Path, frames: dict[str, int], max_spread_ms: float = 1500.0) -> dict | None:
    """Sanity check: ffmpeg_start + flash_ms should be about the same wall time for all cameras.

    The real flash is one event, so large disagreement means a wrong frame somewhere.
    Returns {"offsets_ms": {cam: ms vs median}, "spread_ms": float, "ok": bool} or None if
    it cannot be computed (missing/unparseable ffmpeg_start).
    """
    starts = session.read_session(sdir).get("ffmpeg_start") or {}
    wall = {}
    for cam, fr in frames.items():
        try:
            t0 = datetime.fromisoformat(str(starts[cam])).timestamp() * 1000
            wall[cam] = t0 + frame_time_ms(sdir / f"{cam}.mp4", fr)
        except Exception:
            continue
    if len(wall) < 2:
        return None
    med = statistics.median(wall.values())
    spread = max(wall.values()) - min(wall.values())
    return {"offsets_ms": {c: w - med for c, w in wall.items()},
            "spread_ms": spread, "ok": spread <= max_spread_ms}


def pick_by_time(sdir, sure, cands, cam, max_off_ms=1000):
    """For an unsure camera: pick the flash candidate that happened at the same real moment
    as the flash in the sure cameras. Real moment = when the camera started recording
    (ffmpeg_start in session.yaml) + the time in the video. Returns a frame, or None to ask."""
    starts = session.read_session(sdir).get("ffmpeg_start") or {}
    if cam not in starts or len(sure) == 0:
        return None                       # imported videos have no start times

    # the real moment of the flash, from the sure cameras
    moments = []
    for other in sure:
        start = datetime.fromisoformat(str(starts[other])).timestamp() * 1000
        moments.append(start + cands[other][0]["ms"])
    flash_moment = statistics.median(moments)

    # the candidates of the unsure camera that happened at about that moment
    start = datetime.fromisoformat(str(starts[cam])).timestamp() * 1000
    close = []
    for c in cands[cam]:
        if abs(start + c["ms"] - flash_moment) <= max_off_ms:
            close.append(c["frame"])

    if len(close) == 1:
        return close[0]
    return None                           # none or more than one close: ask


def import_session(cfg, sources: list[str], suffix: str = "", notes: str = "",
                   folder: str = "") -> Path | None:
    """Create a NEW session from existing videos (no cameras needed).

    sources: video files and/or folders with *.mp4. They become cam1.mp4, cam2.mp4, ... in the
    order given (files inside a folder are sorted by name). Returns the session dir or None.
    """
    files: list[Path] = []
    for s in sources:
        p = Path(s)
        if p.is_dir():
            files += sorted(p.glob("*.mp4"))
        elif p.is_file():
            files.append(p)
        else:
            log.error("Not found: %s", p)
            return None
    if not 1 <= len(files) <= 4:
        log.error("Need 1-4 videos, got %d", len(files))
        return None

    raw = config.raw_dir(cfg)
    name = folder or session.next_session_name(raw, suffix)
    sdir = raw / name
    if sdir.exists():
        log.error("Folder already exists: %s (pick another --folder name)", sdir)
        return None
    sdir.mkdir(parents=True)
    log.info("Session: %s (imported)", name)

    video = {}
    for i, f in enumerate(files, 1):
        dst = sdir / f"cam{i}.mp4"
        log.info("cam%d <- %s", i, f)
        shutil.copy2(f, dst)
        try:
            video[f"cam{i}"] = {k: v for k, v in video_info(str(dst), cfg["recording"]["ffprobe"]).items() if v}
        except Exception:
            pass

    session.write_session(sdir, {
        "date": date.today().isoformat(),
        "notes": notes or "imported",
        "imported_from": [str(f) for f in files],
        "video": video,
        "flash_frames": None,
        "flash_ms": None,
    })
    return sdir


def extract_session(cfg, sdir: Path, fps: float | None = None, fmt: str | None = None,
                    skip_after_s: float | None = None, overwrite: bool = False) -> dict[str, list[dict]] | None:
    """Cut frames of every camera with frames.extract_frames into data/processed/<run>/training/all/<cam>/.

    Uses flash_ms from session.yaml, so all cameras are sampled at the same real moments
    (flash + skip_after_s + k/fps). Defaults come from cfg["frames"] (fps, format, skip_after_flash_s,
    jpeg_quality, png_compression) if present, else fps=5, jpg, 0 s, 95. Also writes <run>/frames.csv.
    Returns {cam: rows} or None on error.
    """
    import csv
    from penalty_system.capture.frames import extract_frames

    fcfg = cfg.get("frames") or {}
    fps = fps or fcfg.get("fps", 5.0)
    fmt = fmt or fcfg.get("format", "jpg")
    skip = skip_after_s if skip_after_s is not None else fcfg.get("skip_after_flash_s", 0.0)

    meta = session.read_session(sdir)
    ff = meta.get("flash_frames") or {}
    fm = dict(meta.get("flash_ms") or {})
    cams = sorted(ff)
    if not cams:
        log.error("No flash_frames in session.yaml - run the flash step first")
        return None

    out_root = config.processed_dir(cfg) / sdir.name / "training" / "all"
    log.info("Extracting %s fps, %s, from flash+%.1fs -> %s", fps, fmt, skip, out_root)

    def work(cam):
        """Cut the frames of one camera, aligned on its flash. Returns (cam, rows)."""
        video = sdir / f"{cam}.mp4"
        flash_ms = fm.get(cam)
        if flash_ms is None:
            flash_ms = frame_time_ms(video, ff[cam])
        rows = extract_frames(video, out_root / cam, fps, fmt=fmt,
                              jpeg_quality=fcfg.get("jpeg_quality", 95),
                              png_compression=fcfg.get("png_compression", 3),
                              flash_ms=flash_ms, skip_after_s=skip, overwrite=overwrite)
        log.info("[%s] %d frames", cam, len(rows))
        return cam, rows

    # one camera after another: 4 at once is slower, because the drive has to write 4 places at once
    result = dict(work(cam) for cam in cams)

    with open(out_root / "frames.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cam", "frame_idx", "video_ms", "flash_rel_ms", "filename"])
        w.writeheader()
        for cam in cams:
            w.writerows(result[cam])
    session.update_session(sdir, extract={"fps": fps, "fmt": fmt, "skip_after_s": skip,
                                          "dir": str(out_root)})
    return result
